"""Live Windows 10/11 Taskbar scanner using Win32 + UI Automation."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import re
import threading
import time
from typing import Dict, List, Optional, Tuple

from runner.game.world_types import AppBlock, PlatformKind, RawTaskbarButton, Rect, TaskbarSnapshot

try:
    import win32con
    import win32gui
except Exception:  # pragma: no cover
    win32con = None
    win32gui = None

try:
    import uiautomation as auto  # type: ignore
except Exception:  # pragma: no cover
    auto = None


RUNNING_WIN_RE = re.compile(r"(\d+)\s+(?:running\s+window|cửa\s+sổ\s+đang\s+chạy)", re.IGNORECASE)
UNREAD_BADGE_RE = re.compile(
    r"(?:^\(\d+\)\s+|\b\d+\s+(?:unread|tin\s+nhắn\s+mới|thông\s+báo\s+mới)\b|has\s+new\s+notification|có\s+thông\s+báo)",
    re.IGNORECASE,
)
SYSTEM_BUTTON_KEYWORDS = (
    "start",
    "bắt đầu",
    "search",
    "tìm kiếm",
    "task view",
    "xem tác vụ",
    "widgets",
    "tiện ích",
    "copilot",
    "chat",
)
TRAY_CONTROL_IDS = ("systemtray", "traynotify", "clock", "notification", "showhiddenicons")
DWMWA_CLOAKED = 14


def parse_running_count(button_name: str) -> int:
    """Parse running window count from localized Windows 10/11 taskbar button names."""
    m = RUNNING_WIN_RE.search(button_name or "")
    if m:
        try:
            return max(1, int(m.group(1)))
        except ValueError:
            return 1
    return 0


def has_unread_signal(text: str) -> bool:
    """Detect unread/notification badge cues in window or taskbar button labels."""
    return bool(UNREAD_BADGE_RE.search(text or ""))


def classify_button_kind(btn: RawTaskbarButton) -> PlatformKind:
    """Map a real taskbar button's runtime state to a gameplay platform type."""
    if btn.is_system:
        return PlatformKind.SYSTEM_PAD
    if btn.has_alert:
        return PlatformKind.ALERT_PING
    if btn.is_active:
        return PlatformKind.ACTIVE_HOME
    if btn.running_windows > 0:
        return PlatformKind.RUNNING_SPRING
    return PlatformKind.PINNED_BLOCK


def build_snapshot_from_buttons(
    screen_width: int,
    screen_height: int,
    taskbar_rect: Rect,
    overlay_height: int,
    raw_buttons: List[RawTaskbarButton],
    tray_left: Optional[float] = None,
    taskbar_hidden: bool = False,
    now_ts: float = 0.0,
) -> TaskbarSnapshot:
    """Convert raw taskbar button rectangles (logical screen coords) into an overlay-local TaskbarSnapshot."""
    overlay_top = float(screen_height - overlay_height)
    tb_top_local = max(24.0, min(float(overlay_height - 16), taskbar_rect.top - overlay_top))
    tb_height = max(28.0, min(72.0, taskbar_rect.height if taskbar_rect.height > 0 else 48.0))
    ground_y = float(overlay_height - 2)

    # Determine safe right boundary so hero & HUD never cover the system tray clock
    default_tray_left = float(screen_width) - 180.0
    safe_right = float(tray_left) - 8.0 if tray_left is not None and tray_left > 240 else default_tray_left
    play_left = 8.0
    play_right = max(play_left + 160.0, min(float(screen_width - 8), safe_right))

    blocks: List[AppBlock] = []
    # Icon top surface sits cleanly along the taskbar icon top so the hero visibly stands ON each icon
    icon_top_y = tb_top_local + max(4.0, tb_height * 0.14)
    icon_bottom_y = min(ground_y, tb_top_local + tb_height - 4.0)

    seen_ids: Dict[str, int] = {}
    for btn in sorted(raw_buttons, key=lambda b: b.rect.left):
        left = max(play_left, btn.rect.left + 2.0)
        right = min(play_right, btn.rect.right - 2.0)
        if right - left < 16.0:
            continue
        kind = classify_button_kind(btn)
        # Running/active/alert icons stand slightly prouder (4px) so they feel distinct as spring/bonus pads
        elevation = 4.0 if kind in (PlatformKind.RUNNING_SPRING, PlatformKind.ACTIVE_HOME, PlatformKind.ALERT_PING) else 0.0
        if kind == PlatformKind.SYSTEM_PAD:
            elevation = -2.0

        base_id = btn.button_id or btn.name or f"btn_{int(left)}"
        count = seen_ids.get(base_id, 0)
        seen_ids[base_id] = count + 1
        uid = base_id if count == 0 else f"{base_id}#{count}"

        block_rect = Rect(left=left, top=icon_top_y - elevation, right=right, bottom=icon_bottom_y)
        blocks.append(
            AppBlock(
                block_id=uid,
                name=btn.name,
                rect=block_rect,
                kind=kind,
                running_windows=btn.running_windows,
                is_active=btn.is_active,
                has_alert=btn.has_alert,
            )
        )

    return TaskbarSnapshot(
        screen_width=screen_width,
        screen_height=screen_height,
        taskbar_rect=taskbar_rect,
        overlay_height=overlay_height,
        play_left=play_left,
        play_right=play_right,
        ground_y=ground_y,
        blocks=blocks,
        taskbar_hidden=taskbar_hidden,
        timestamp=now_ts,
    )


def _is_window_cloaked(hwnd: int) -> bool:
    try:
        cloaked = wt.INT(0)
        hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(
            wt.HWND(hwnd), wt.DWORD(DWMWA_CLOAKED), ctypes.byref(cloaked), ctypes.sizeof(cloaked)
        )
        return hr == 0 and cloaked.value != 0
    except Exception:
        return False


def _collect_open_window_titles() -> Tuple[str, List[str]]:
    """Return (foreground_title_lower, list_of_visible_window_titles) safely via Win32."""
    if win32gui is None:
        return "", []
    fg_title = ""
    try:
        fg = win32gui.GetForegroundWindow()
        if fg:
            fg_title = (win32gui.GetWindowText(fg) or "").strip()
    except Exception:
        pass

    titles: List[str] = []

    def _cb(hwnd: int, _lparam: object) -> bool:
        try:
            if not win32gui.IsWindowVisible(hwnd) or _is_window_cloaked(hwnd):
                return True
            t = (win32gui.GetWindowText(hwnd) or "").strip()
            if t and len(t) >= 2:
                titles.append(t)
        except Exception:
            pass
        return True

    try:
        win32gui.EnumWindows(_cb, None)
    except Exception:
        pass
    return fg_title, titles


class TaskbarScanner:
    """Background UIA + Win32 scanner reading real taskbar buttons at ~2 Hz without blocking the UI thread."""

    def __init__(self, screen_width: int, screen_height: int, dpr: float = 1.0, overlay_height: int = 152) -> None:
        self.screen_width = max(640, int(screen_width))
        self.screen_height = max(480, int(screen_height))
        self.dpr = max(1.0, float(dpr))
        self.overlay_height = int(overlay_height)

        default_tb = Rect(0.0, float(self.screen_height - 48), float(self.screen_width), float(self.screen_height))
        self._snapshot = build_snapshot_from_buttons(
            self.screen_width, self.screen_height, default_tb, self.overlay_height, []
        )
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def update_display_metrics(self, screen_width: int, screen_height: int, dpr: float) -> None:
        with self._lock:
            self.screen_width = max(640, int(screen_width))
            self.screen_height = max(480, int(screen_height))
            self.dpr = max(1.0, float(dpr))

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, name="TaskbarScanner", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None

    def get_snapshot(self) -> TaskbarSnapshot:
        with self._lock:
            return self._snapshot

    def _loop(self) -> None:
        # Initialize COM apartment for UIA inside worker thread
        com_ctx = None
        if auto is not None:
            try:
                com_ctx = auto.UIAutomationInitializerInThread()
            except Exception:
                com_ctx = None
        try:
            while not self._stop_event.is_set():
                snap = self._scan_once()
                if snap is not None:
                    with self._lock:
                        self._snapshot = snap
                self._stop_event.wait(0.45)
        finally:
            if com_ctx is not None:
                try:
                    del com_ctx
                except Exception:
                    pass

    def _scan_once(self) -> Optional[TaskbarSnapshot]:
        with self._lock:
            sw, sh, dpr, ov_h = self.screen_width, self.screen_height, self.dpr, self.overlay_height

        tb_rect = Rect(0.0, float(sh - 48), float(sw), float(sh))
        taskbar_hidden = False
        tray_hwnd = 0

        if win32gui is not None:
            try:
                tray_hwnd = win32gui.FindWindow("Shell_TrayWnd", None)
                if tray_hwnd:
                    l, t, r, b = win32gui.GetWindowRect(tray_hwnd)
                    tb_rect = Rect(l / dpr, t / dpr, r / dpr, b / dpr)
                    # Auto-hide taskbar slides off the bottom edge
                    if tb_rect.top >= sh - 4 or tb_rect.height <= 4:
                        taskbar_hidden = True
            except Exception:
                pass

        raw_buttons: List[RawTaskbarButton] = []
        tray_left: Optional[float] = None

        if tray_hwnd and auto is not None and not taskbar_hidden:
            fg_title, open_titles = _collect_open_window_titles()
            fg_low = fg_title.lower()
            open_low = [t.lower() for t in open_titles]
            try:
                root = auto.ControlFromHandle(tray_hwnd)
                if root is not None:
                    tray_left = self._collect_uia_buttons(root, dpr, sw, tb_rect, fg_low, open_low, raw_buttons)
            except Exception:
                pass

        return build_snapshot_from_buttons(
            screen_width=sw,
            screen_height=sh,
            taskbar_rect=tb_rect,
            overlay_height=ov_h,
            raw_buttons=raw_buttons,
            tray_left=tray_left,
            taskbar_hidden=taskbar_hidden,
            now_ts=time.monotonic(),
        )

    def _collect_uia_buttons(
        self,
        root: object,
        dpr: float,
        screen_width: int,
        tb_rect: Rect,
        fg_low: str,
        open_low: List[str],
        out_buttons: List[RawTaskbarButton],
    ) -> Optional[float]:
        tray_left: Optional[float] = None
        queue: List[Tuple[object, int]] = [(root, 0)]
        visited = 0
        max_nodes = 140

        while queue and visited < max_nodes:
            node, depth = queue.pop(0)
            visited += 1
            if depth > 6:
                continue
            try:
                children = node.GetChildren()
            except Exception:
                continue

            for ch in children:
                try:
                    ctype = ch.ControlTypeName or ""
                    cname = (ch.ClassName or "").strip()
                    aid = (ch.AutomationId or "").strip()
                    name = (ch.Name or "").strip()
                    br = ch.BoundingRectangle
                    if not br or br.width() <= 0 or br.height() <= 0:
                        queue.append((ch, depth + 1))
                        continue

                    r = Rect(br.left / dpr, br.top / dpr, br.right / dpr, br.bottom / dpr)
                    cname_low = cname.lower()
                    aid_low = aid.lower()
                    name_low = name.lower()

                    # Detect System Tray left edge so we keep the clock area 100% clear
                    if (
                        any(tok in cname_low or tok in aid_low for tok in TRAY_CONTROL_IDS)
                        and r.left > screen_width * 0.60
                    ):
                        if tray_left is None or r.left < tray_left:
                            tray_left = r.left
                        continue

                    if ctype == "ButtonControl" and 16 <= r.width <= 190 and 16 <= r.height <= tb_rect.height + 8:
                        if r.left > screen_width * 0.80 and not aid.startswith("Appid:"):
                            if tray_left is None or r.left < tray_left:
                                tray_left = r.left
                            continue

                        is_app_btn = (
                            aid.startswith("Appid:")
                            or "tasklistbutton" in cname_low
                            or "mstasklist" in cname_low
                        )
                        is_sys_btn = (
                            not is_app_btn
                            and any(k in name_low or k in aid_low for k in SYSTEM_BUTTON_KEYWORDS)
                            and r.width <= 160
                        )
                        if not is_app_btn and not is_sys_btn:
                            continue

                        running = parse_running_count(name)
                        short_app = re.sub(r"\s*[-–—]\s*\d+\s+(?:running\s+window|cửa\s+sổ).*$", "", name, flags=re.IGNORECASE).strip()
                        short_low = short_app.lower()

                        # Match against visible windows when UIA label omits running count
                        if is_app_btn and running == 0 and len(short_low) >= 3:
                            if any(short_low in t for t in open_low):
                                running = 1

                        is_active = bool(is_app_btn and len(short_low) >= 3 and short_low in fg_low)
                        alert = bool(
                            is_app_btn
                            and (
                                has_unread_signal(name)
                                or (len(short_low) >= 3 and any(short_low in t and has_unread_signal(t) for t in open_low))
                            )
                        )

                        out_buttons.append(
                            RawTaskbarButton(
                                button_id=aid or short_app or name,
                                name=short_app or name or "App",
                                rect=r,
                                is_system=is_sys_btn,
                                running_windows=running,
                                is_active=is_active,
                                has_alert=alert,
                            )
                        )
                        continue
                except Exception:
                    continue

                if depth < 6:
                    queue.append((ch, depth + 1))

        return tray_left

"""Screen guard: detects fullscreen apps and taskbar popups so the overlay yields cleanly."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from typing import Tuple

from runner.game.world_types import Rect

try:
    import win32gui
except Exception:  # pragma: no cover
    win32gui = None


IGNORED_FULLSCREEN_CLASSES = {
    "Progman",
    "WorkerW",
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
    "Windows.UI.Core.CoreWindow",
    "ApplicationFrameWindow_Dummy",
}
POPUP_CLASSES = {
    "TaskListThumbnailWnd",
    "Windows.UI.Core.CoreWindow",
    "NotifyIconOverflowWindow",
    "TopLevelWindowForOverflowXamlIsland",
}


class ScreenGuard:
    """Monitors fullscreen windows and taskbar flyouts/thumbnails to keep work unobstructed."""

    def __init__(self, own_hwnd: int = 0) -> None:
        self.own_hwnd = int(own_hwnd)

    def set_own_hwnd(self, hwnd: int) -> None:
        self.own_hwnd = int(hwnd)

    def is_fullscreen_active(self, screen_phys_rect: Rect) -> bool:
        """Return True if another foreground window covers the entire primary monitor."""
        if win32gui is None:
            return False
        try:
            fg = win32gui.GetForegroundWindow()
            if not fg or fg == self.own_hwnd:
                return False
            cls = win32gui.GetClassName(fg) or ""
            if cls in IGNORED_FULLSCREEN_CLASSES:
                return False
            l, t, r, b = win32gui.GetWindowRect(fg)
            tol = 4
            return (
                l <= screen_phys_rect.left + tol
                and t <= screen_phys_rect.top + tol
                and r >= screen_phys_rect.right - tol
                and b >= screen_phys_rect.bottom - tol
            )
        except Exception:
            return False

    def is_taskbar_popup_visible(self) -> bool:
        """Return True when taskbar hover previews, Start menu, or tray flyouts are open."""
        if win32gui is None:
            return False
        try:
            for cls in ("TaskListThumbnailWnd", "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland"):
                hwnd = win32gui.FindWindow(cls, None)
                if hwnd and win32gui.IsWindowVisible(hwnd):
                    l, t, r, b = win32gui.GetWindowRect(hwnd)
                    if (r - l) > 10 and (b - t) > 10:
                        return True
            fg = win32gui.GetForegroundWindow()
            if fg and fg != self.own_hwnd:
                fg_cls = win32gui.GetClassName(fg) or ""
                if fg_cls == "Windows.UI.Core.CoreWindow":
                    title = (win32gui.GetWindowText(fg) or "").lower()
                    if any(k in title for k in ("start", "search", "notification", "quick settings", "bắt đầu", "tìm kiếm")):
                        return True
        except Exception:
            return False
        return False

    def get_foreground_hwnd(self) -> int:
        if win32gui is None:
            return 0
        try:
            return int(win32gui.GetForegroundWindow() or 0)
        except Exception:
            return 0

    def is_shell_or_tray_hwnd(self, hwnd: int) -> bool:
        """Return True if hwnd belongs to Windows taskbar, tray popup, or our own Qt popup menu."""
        if not hwnd or hwnd == self.own_hwnd or win32gui is None:
            return True
        try:
            cls = win32gui.GetClassName(hwnd) or ""
            return cls in {
                "Shell_TrayWnd",
                "Shell_SecondaryTrayWnd",
                "NotifyIconOverflowWindow",
                "TopLevelWindowForOverflowXamlIsland",
                "TaskListThumbnailWnd",
                "Qt682QWindowPopupDropShadowSaveBits",
            } or cls.startswith("Qt6")
        except Exception:
            return False

    def get_primary_physical_rect(self) -> Rect:
        try:
            user32 = ctypes.windll.user32
            w = int(user32.GetSystemMetrics(0))
            h = int(user32.GetSystemMetrics(1))
            if w > 0 and h > 0:
                return Rect(0.0, 0.0, float(w), float(h))
        except Exception:
            pass
        return Rect(0.0, 0.0, 1920.0, 1080.0)


def check_cursor_in_rect(rect_phys: Rect) -> Tuple[bool, Tuple[int, int]]:
    """Read global cursor position in physical pixels."""
    pt = wt.POINT()
    try:
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        inside = rect_phys.left <= pt.x <= rect_phys.right and rect_phys.top <= pt.y <= rect_phys.bottom
        return inside, (int(pt.x), int(pt.y))
    except Exception:
        return False, (0, 0)

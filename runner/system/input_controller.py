"""Work-safe keyboard controller with Alt+G play toggle and 0ms Boss Key stealth."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import threading
from dataclasses import dataclass
from typing import Callable, Optional, Set

from runner.game.world_types import GameMode


# Windows Virtual Key codes
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_A = 0x41
VK_D = 0x44
VK_G = 0x47
VK_W = 0x57
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_LWIN = 0x5B
VK_RWIN = 0x5C

MODIFIER_VKS = {
    VK_SHIFT, VK_LSHIFT, VK_RSHIFT,
    VK_CONTROL, VK_LCONTROL, VK_RCONTROL,
    VK_MENU, VK_LMENU, VK_RMENU,
    VK_LWIN, VK_RWIN,
}
GAME_CONTROL_VKS = {VK_LEFT, VK_RIGHT, VK_UP, VK_SPACE, VK_A, VK_D, VK_W}


@dataclass
class KeyEventDecision:
    """Result of evaluating a single key event through the stealth state machine."""

    swallow: bool = False
    new_mode: Optional[GameMode] = None
    jump_pressed: bool = False


class StealthInputState:
    """Pure, unit-testable state machine guaranteeing work typing is never disrupted."""

    def __init__(self, initial_mode: GameMode = GameMode.PLAY, auto_chill_on_work: bool = True) -> None:
        self.mode: GameMode = initial_mode
        self.auto_chill_on_work: bool = auto_chill_on_work
        self._held_keys: Set[int] = set()
        self._held_modifiers: Set[int] = set()
        self._alt_g_latched: bool = False
        self._boss_chord_latched: bool = False
        self._lock = threading.Lock()

    def set_mode(self, mode: GameMode) -> None:
        with self._lock:
            self.mode = mode
            if mode != GameMode.PLAY:
                self._held_keys.clear()

    def sync_live_modifiers(self, ctrl: bool, shift: bool, alt: bool) -> None:
        """Sync modifier state from OS GetAsyncKeyState so Alt+Tab never leaves modifiers stuck."""
        with self._lock:
            self._held_modifiers.clear()
            if ctrl:
                self._held_modifiers.add(VK_CONTROL)
            if shift:
                self._held_modifiers.add(VK_SHIFT)
            if alt:
                self._held_modifiers.add(VK_MENU)

    def get_mode(self) -> GameMode:
        with self._lock:
            return self.mode

    def get_move_input(self) -> tuple[int, bool]:
        """Return (move_dir in {-1, 0, 1}, jump_held)."""
        with self._lock:
            if self.mode != GameMode.PLAY:
                return 0, False
            left = (VK_LEFT in self._held_keys) or (VK_A in self._held_keys)
            right = (VK_RIGHT in self._held_keys) or (VK_D in self._held_keys)
            jump = (VK_SPACE in self._held_keys) or (VK_UP in self._held_keys) or (VK_W in self._held_keys)
            move = (-1 if left else 0) + (1 if right else 0)
            return move, jump

    def _is_ctrl_held(self) -> bool:
        return bool(self._held_modifiers & {VK_CONTROL, VK_LCONTROL, VK_RCONTROL})

    def _is_shift_held(self) -> bool:
        return bool(self._held_modifiers & {VK_SHIFT, VK_LSHIFT, VK_RSHIFT})

    def _is_alt_held(self) -> bool:
        return bool(self._held_modifiers & {VK_MENU, VK_LMENU, VK_RMENU})

    def handle_key(self, vk: int, is_down: bool) -> KeyEventDecision:
        """Process a key-down/key-up event and decide whether to swallow it or switch modes."""
        with self._lock:
            if vk in MODIFIER_VKS:
                if is_down:
                    self._held_modifiers.add(vk)
                else:
                    self._held_modifiers.discard(vk)
                return KeyEventDecision(swallow=False)

            if not is_down:
                if vk == VK_G:
                    self._alt_g_latched = False
                if vk == VK_SPACE:
                    self._boss_chord_latched = False

            ctrl = self._is_ctrl_held()
            shift = self._is_shift_held()
            alt = self._is_alt_held()

            # 1. Global Boss Key: Ctrl + Shift + Space -> instant 0ms hide from ANY mode
            if is_down and vk == VK_SPACE and ctrl and shift and not alt:
                if self._boss_chord_latched:
                    return KeyEventDecision(swallow=True)
                self._boss_chord_latched = True
                self.mode = GameMode.BOSS_HIDDEN
                self._held_keys.clear()
                return KeyEventDecision(swallow=True, new_mode=GameMode.BOSS_HIDDEN)

            # 2. Global Play Toggle: Alt + G -> toggles PLAY <-> CHILL (and restores from BOSS_HIDDEN -> PLAY)
            if is_down and vk == VK_G and alt and not ctrl:
                if self._alt_g_latched:
                    return KeyEventDecision(swallow=True)
                self._alt_g_latched = True
                if self.mode == GameMode.PLAY:
                    self.mode = GameMode.CHILL
                    self._held_keys.clear()
                else:
                    self.mode = GameMode.PLAY
                return KeyEventDecision(swallow=True, new_mode=self.mode)

            # 3. Outside PLAY mode, pass 100% of normal keys untouched to work apps
            if self.mode != GameMode.PLAY:
                if not is_down:
                    self._held_keys.discard(vk)
                return KeyEventDecision(swallow=False)

            # 4. In PLAY mode: Esc is an instant 1-finger Boss Key!
            if is_down and vk == VK_ESCAPE:
                self.mode = GameMode.BOSS_HIDDEN
                self._held_keys.clear()
                return KeyEventDecision(swallow=True, new_mode=GameMode.BOSS_HIDDEN)

            # 5. In PLAY mode: ctrl/alt shortcuts (Ctrl+C, Alt+Tab, etc.) immediately release into CHILL
            if ctrl or alt:
                if is_down and self.auto_chill_on_work:
                    self.mode = GameMode.CHILL
                    self._held_keys.clear()
                    return KeyEventDecision(swallow=False, new_mode=GameMode.CHILL)
                return KeyEventDecision(swallow=False)

            # 6. Game movement / jump keys
            if vk in GAME_CONTROL_VKS:
                was_down = vk in self._held_keys
                if is_down:
                    self._held_keys.add(vk)
                else:
                    self._held_keys.discard(vk)
                jump_edge = is_down and not was_down and vk in (VK_SPACE, VK_UP, VK_W)
                return KeyEventDecision(swallow=True, jump_pressed=jump_edge)

            # 7. Any other normal typing key while in PLAY -> user started typing for work -> release to CHILL
            if is_down and self.auto_chill_on_work:
                self.mode = GameMode.CHILL
                self._held_keys.clear()
                return KeyEventDecision(swallow=False, new_mode=GameMode.CHILL)
            return KeyEventDecision(swallow=False)


# Low-level Win32 keyboard hook structures
WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wt.DWORD),
        ("scanCode", wt.DWORD),
        ("flags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM)


class GlobalKeyboardController:
    """Runs a dedicated Win32 WH_KEYBOARD_LL pump thread to drive StealthInputState."""

    def __init__(
        self,
        state: StealthInputState,
        on_mode_change: Optional[Callable[[GameMode], None]] = None,
        on_jump: Optional[Callable[[], None]] = None,
    ) -> None:
        self.state = state
        self._on_mode_change = on_mode_change
        self._on_jump = on_jump
        self._thread: Optional[threading.Thread] = None
        self._thread_id: int = 0
        self._hook_handle: Optional[int] = None
        self._hook_proc: Optional[HOOKPROC] = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run_pump, name="GlobalKeyboardHook", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
            self._thread_id = 0

    def _run_pump(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = int(kernel32.GetCurrentThreadId())

        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wt.HINSTANCE, wt.DWORD]
        user32.SetWindowsHookExW.restype = wt.HANDLE
        user32.CallNextHookEx.argtypes = [wt.HANDLE, ctypes.c_int, wt.WPARAM, wt.LPARAM]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.UnhookWindowsHookEx.argtypes = [wt.HANDLE]
        user32.UnhookWindowsHookEx.restype = wt.BOOL

        user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        user32.GetAsyncKeyState.restype = ctypes.c_short

        def _low_level_cb(n_code: int, w_param: int, l_param: int) -> int:
            if n_code >= 0 and l_param:
                is_down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_up = w_param in (WM_KEYUP, WM_SYSKEYUP)
                if is_down or is_up:
                    kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    vk = int(kb.vkCode)
                    if vk not in MODIFIER_VKS:
                        ctrl_now = bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
                        shift_now = bool(user32.GetAsyncKeyState(VK_SHIFT) & 0x8000)
                        alt_now = bool(user32.GetAsyncKeyState(VK_MENU) & 0x8000)
                        self.state.sync_live_modifiers(ctrl_now, shift_now, alt_now)
                    decision = self.state.handle_key(vk, is_down)
                    if decision.new_mode is not None and self._on_mode_change is not None:
                        try:
                            self._on_mode_change(decision.new_mode)
                        except Exception:
                            pass
                    if decision.jump_pressed and self._on_jump is not None:
                        try:
                            self._on_jump()
                        except Exception:
                            pass
                    if decision.swallow:
                        return 1
            return int(user32.CallNextHookEx(self._hook_handle, n_code, w_param, l_param))

        self._hook_proc = HOOKPROC(_low_level_cb)
        self._hook_handle = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc, None, 0)
        if not self._hook_handle:
            return

        msg = wt.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if self._hook_handle:
                user32.UnhookWindowsHookEx(self._hook_handle)
                self._hook_handle = None

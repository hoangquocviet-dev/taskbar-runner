"""Win32 overlay flags, topmost enforcement, and single-instance mutex."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from typing import Optional

try:
    import win32con
    import win32gui
except Exception:  # pragma: no cover - non-Windows test fallback
    win32con = None
    win32gui = None


ERROR_ALREADY_EXISTS = 183


class SingleInstanceGuard:
    """Prevents launching multiple Taskbar Runner processes simultaneously."""

    def __init__(self, mutex_name: str = "Local\\TaskbarRunnerSingleInstanceV1") -> None:
        self._mutex_name = mutex_name
        self._handle: Optional[int] = None

    def acquire(self) -> bool:
        try:
            kernel32 = ctypes.windll.kernel32
            kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
            kernel32.CreateMutexW.restype = wt.HANDLE
            kernel32.GetLastError.restype = wt.DWORD
            handle = kernel32.CreateMutexW(None, False, self._mutex_name)
            if not handle:
                return True
            self._handle = int(handle)
            if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
                self.release()
                return False
            return True
        except Exception:
            return True

    def release(self) -> None:
        if self._handle:
            try:
                ctypes.windll.kernel32.CloseHandle(wt.HANDLE(self._handle))
            except Exception:
                pass
            self._handle = None


def set_overlay_window_flags(hwnd: int, click_through: bool = True) -> None:
    """Configure an overlay HWND to be transparent, topmost, non-activating, and click-through."""
    if not hwnd or win32gui is None or win32con is None:
        return
    try:
        ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        ex_style |= (
            win32con.WS_EX_LAYERED
            | win32con.WS_EX_TOPMOST
            | win32con.WS_EX_TOOLWINDOW
            | win32con.WS_EX_NOACTIVATE
        )
        if click_through:
            ex_style |= win32con.WS_EX_TRANSPARENT
        else:
            ex_style &= ~win32con.WS_EX_TRANSPARENT
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)
    except Exception:
        pass


def assert_topmost(hwnd: int) -> None:
    """Keep the overlay cleanly above the Windows 11 Taskbar without stealing focus."""
    if not hwnd or win32gui is None or win32con is None:
        return
    try:
        win32gui.SetWindowPos(
            hwnd,
            win32con.HWND_TOPMOST,
            0,
            0,
            0,
            0,
            win32con.SWP_NOMOVE
            | win32con.SWP_NOSIZE
            | win32con.SWP_NOACTIVATE
            | win32con.SWP_SHOWWINDOW,
        )
    except Exception:
        pass

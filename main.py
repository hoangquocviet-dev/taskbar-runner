"""Taskbar Runner — 2D platformer living on your Windows Taskbar."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from runner.config import AppConfig
from runner.system.win32_overlay import SingleInstanceGuard
from runner.ui.overlay_window import TaskbarOverlayWindow
from runner.ui.tray_menu import TaskbarTrayController


def _resource_path(rel: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel


def main() -> int:
    # Ensure crisp DPI scaling on Windows 10/11
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

    guard = SingleInstanceGuard()
    if not guard.acquire():
        return 0

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Taskbar Runner")

    config = AppConfig.load()
    overlay = TaskbarOverlayWindow(config)
    icon_file = _resource_path("assets/icons/taskbar_runner.ico")
    tray = TaskbarTrayController(overlay, icon_path=icon_file)

    overlay.start()
    tray.show()

    try:
        return int(app.exec())
    finally:
        tray.hide()
        overlay.shutdown()
        guard.release()


if __name__ == "__main__":
    raise SystemExit(main())

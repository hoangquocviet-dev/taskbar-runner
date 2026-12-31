"""Transparent, click-through 60fps PySide6 overlay window anchored to the Windows Taskbar."""

from __future__ import annotations

import time
from typing import Optional

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget

from runner.config import AppConfig
from runner.game.engine import TaskbarGameEngine
from runner.game.world_types import GameMode, HeroCharacter
from runner.render.renderer import TaskbarRenderer
from runner.system.input_controller import GlobalKeyboardController, StealthInputState
from runner.system.screen_guard import ScreenGuard
from runner.system.taskbar_scanner import TaskbarScanner
from runner.system.win32_overlay import assert_topmost, set_overlay_window_flags


class TaskbarOverlayWindow(QWidget):
    """Frameless transparent strip resting along the bottom of the primary display."""

    mode_changed = Signal(str)

    def __init__(self, config: AppConfig) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.config = config
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        screen = QGuiApplication.primaryScreen()
        geo = screen.geometry()
        self._dpr = max(1.0, float(screen.devicePixelRatio()))
        self._screen_w = int(geo.width())
        self._screen_h = int(geo.height())
        self._overlay_h = int(config.overlay_height)
        self.setGeometry(geo.left(), geo.bottom() - self._overlay_h + 1, self._screen_w, self._overlay_h)

        self.scanner = TaskbarScanner(self._screen_w, self._screen_h, dpr=self._dpr, overlay_height=self._overlay_h)
        self.guard = ScreenGuard(own_hwnd=0)
        self.input_state = StealthInputState(
            initial_mode=GameMode.PLAY,
            auto_chill_on_work=config.auto_chill_on_work,
        )
        self.engine = TaskbarGameEngine(config=config, initial_snapshot=self.scanner.get_snapshot())
        self.engine.set_mode(GameMode.PLAY)
        self.renderer = TaskbarRenderer()

        self._keyboard = GlobalKeyboardController(
            state=self.input_state,
            on_mode_change=self._on_hook_mode_change,
            on_jump=self.engine.notify_jump_pressed,
        )

        self._last_tick = time.monotonic()
        self._topmost_accum = 0.0
        self._guard_accum = 0.0
        self._fullscreen_hidden = False
        self._popup_dimmed = False
        self._last_fg_hwnd = 0
        self._play_grace_until = time.monotonic() + 2.0

        self.mode_changed.connect(self._apply_mode_on_ui_thread)

        self._timer = QTimer(self)
        self._timer.setInterval(16)  # ~60 FPS
        self._timer.timeout.connect(self._on_frame)

    def start(self) -> None:
        self.show()
        hwnd = int(self.winId())
        self.guard.set_own_hwnd(hwnd)
        set_overlay_window_flags(hwnd, click_through=True)
        assert_topmost(hwnd)
        self.scanner.start()
        self._keyboard.start()
        self._last_tick = time.monotonic()
        self._timer.start()

    def shutdown(self) -> None:
        self._timer.stop()
        self._keyboard.stop()
        self.scanner.stop()
        self.config.save()
        self.close()

    def _on_hook_mode_change(self, new_mode: GameMode) -> None:
        # Cross-thread safe dispatch into Qt UI thread
        self.mode_changed.emit(new_mode.value)

    def set_mode_from_ui(self, mode: GameMode) -> None:
        self.input_state.set_mode(mode)
        self._apply_mode_on_ui_thread(mode.value)

    def _apply_mode_on_ui_thread(self, mode_val: str) -> None:
        mode = GameMode(mode_val)
        self.engine.set_mode(mode)
        if mode == GameMode.BOSS_HIDDEN:
            # 0ms instant Boss Key hide!
            self.setWindowOpacity(0.0)
            self.hide()
        else:
            if not self._fullscreen_hidden:
                self.setWindowOpacity(0.18 if self._popup_dimmed else 1.0)
                self.show()
                hwnd = int(self.winId())
                set_overlay_window_flags(hwnd, click_through=True)
                assert_topmost(hwnd)
            if mode == GameMode.PLAY:
                # 1.8s grace period so closing a tray menu / Shell_TrayWnd focus flash never kicks user back to CHILL
                self._play_grace_until = time.monotonic() + 1.8
                self._last_fg_hwnd = 0

    def set_character(self, char: HeroCharacter) -> None:
        self.engine.set_character(char)
        self.update()

    def set_sound_enabled(self, enabled: bool) -> None:
        self.engine.set_sound_enabled(enabled)

    def set_stealth_hud(self, enabled: bool) -> None:
        self.config.stealth_hud = bool(enabled)
        self.config.save()
        self.update()

    def set_auto_chill_on_work(self, enabled: bool) -> None:
        self.config.auto_chill_on_work = bool(enabled)
        self.input_state.auto_chill_on_work = bool(enabled)
        self.config.save()

    def reset_high_score(self) -> None:
        self.engine.reset_high_score()
        self.update()

    def _sync_screen_geometry(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.geometry()
        dpr = max(1.0, float(screen.devicePixelRatio()))
        if geo.width() != self._screen_w or geo.height() != self._screen_h or abs(dpr - self._dpr) > 0.01:
            self._screen_w = int(geo.width())
            self._screen_h = int(geo.height())
            self._dpr = dpr
            self.setGeometry(geo.left(), geo.bottom() - self._overlay_h + 1, self._screen_w, self._overlay_h)
            self.scanner.update_display_metrics(self._screen_w, self._screen_h, dpr)

    def _on_frame(self) -> None:
        now = time.monotonic()
        dt = max(0.001, min(0.05, now - self._last_tick))
        self._last_tick = now

        if self.engine.mode == GameMode.BOSS_HIDDEN:
            return

        # Periodic screen guard + topmost check (~4 Hz)
        self._guard_accum += dt
        if self._guard_accum >= 0.25:
            self._guard_accum = 0.0
            self._sync_screen_geometry()

            if self.config.auto_hide_fullscreen:
                phys = self.guard.get_primary_physical_rect()
                fs = self.guard.is_fullscreen_active(phys)
                if fs != self._fullscreen_hidden:
                    self._fullscreen_hidden = fs
                    if fs:
                        self.hide()
                    elif self.engine.mode != GameMode.BOSS_HIDDEN:
                        self.show()
                        assert_topmost(int(self.winId()))

            if not self._fullscreen_hidden:
                popup = self.guard.is_taskbar_popup_visible()
                if popup != self._popup_dimmed:
                    self._popup_dimmed = popup
                    self.setWindowOpacity(0.18 if popup else 1.0)

                # If user intentionally switched to a different work window after the grace period, release keyboard cleanly
                if self.engine.mode == GameMode.PLAY and self.config.auto_chill_on_work:
                    fg = self.guard.get_foreground_hwnd()
                    if now < self._play_grace_until:
                        if fg and not self.guard.is_shell_or_tray_hwnd(fg):
                            self._last_fg_hwnd = fg
                    elif fg and not self.guard.is_shell_or_tray_hwnd(fg):
                        if self._last_fg_hwnd and fg != self._last_fg_hwnd:
                            self._last_fg_hwnd = fg
                            self.set_mode_from_ui(GameMode.CHILL)
                            return
                        self._last_fg_hwnd = fg

                self._topmost_accum += 0.25
                if self._topmost_accum >= 0.50:
                    self._topmost_accum = 0.0
                    assert_topmost(int(self.winId()))

        if self._fullscreen_hidden:
            return

        snap = self.scanner.get_snapshot()
        move_dir, jump_held = self.input_state.get_move_input()
        self.engine.update(snap, dt, move_dir=move_dir, jump_held=jump_held)
        self.update()

    def paintEvent(self, _event: Optional[object]) -> None:
        painter = QPainter(self)
        try:
            self.renderer.render(painter, self.engine, self.width(), self.height())
        finally:
            painter.end()

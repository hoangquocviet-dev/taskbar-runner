"""System tray icon & context menu for Taskbar Runner."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from runner.game.world_types import GameMode, HeroCharacter
from runner.render import sprites
from runner.ui.overlay_window import TaskbarOverlayWindow


def _build_pixel_tray_icon(stealth: bool = False) -> QIcon:
    """Draw a crisp 32x32 pixel icon dynamically (neutral gray dot in Boss Hidden mode)."""
    pm = QPixmap(32, 32)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    try:
        if stealth:
            p.setBrush(QColor("#64748B"))
            p.setPen(QColor("#475569"))
            p.drawEllipse(9, 9, 14, 14)
        else:
            px = 2
            ox, oy = 4, 5
            for r_idx, row in enumerate(sprites.CAT_RUN_1):
                for c_idx, ch in enumerate(row):
                    hx = sprites.CAT_PALETTE.get(ch)
                    if hx:
                        p.fillRect(ox + c_idx * px, oy + r_idx * px, px, px, QColor(hx))
    finally:
        p.end()
    return QIcon(pm)


class TaskbarTrayController:
    """Manages tray icon, stealth tooltip, mode switches, hero picker, and clean exit."""

    def __init__(self, overlay: TaskbarOverlayWindow, icon_path: Path | None = None) -> None:
        self.overlay = overlay
        self._normal_icon = QIcon(str(icon_path)) if (icon_path and icon_path.exists()) else _build_pixel_tray_icon(False)
        self._stealth_icon = _build_pixel_tray_icon(True)

        self.tray = QSystemTrayIcon(self._normal_icon, overlay)
        self.tray.setToolTip("Taskbar Runner — Alt+G: Play | Esc: Boss Hide")
        self.tray.activated.connect(self._on_tray_activated)

        self.menu = QMenu()
        self._build_menu()
        self.tray.setContextMenu(self.menu)
        self.overlay.mode_changed.connect(self._sync_mode_ui)

    def show(self) -> None:
        self.tray.show()

    def hide(self) -> None:
        self.tray.hide()

    def _build_menu(self) -> None:
        self.act_play = QAction("▶ Play Mode (Alt+G)", self.menu, checkable=True)
        self.act_chill = QAction("☕ Chill Mode (Idle Pet)", self.menu, checkable=True)
        self.act_boss = QAction("🫥 Boss Hide 0ms (Ctrl+Shift+Space)", self.menu, checkable=True)

        mode_group = QActionGroup(self.menu)
        mode_group.setExclusive(True)
        for act in (self.act_play, self.act_chill, self.act_boss):
            mode_group.addAction(act)
        self.act_chill.setChecked(True)

        self.act_play.triggered.connect(lambda: self.overlay.set_mode_from_ui(GameMode.PLAY))
        self.act_chill.triggered.connect(lambda: self.overlay.set_mode_from_ui(GameMode.CHILL))
        self.act_boss.triggered.connect(lambda: self.overlay.set_mode_from_ui(GameMode.BOSS_HIDDEN))

        self.menu.addAction(self.act_play)
        self.menu.addAction(self.act_chill)
        self.menu.addAction(self.act_boss)
        self.menu.addSeparator()

        # Hero selector
        hero_menu = self.menu.addMenu("🎮 Hero Character")
        hero_group = QActionGroup(hero_menu)
        hero_group.setExclusive(True)

        self.act_cat = QAction("🐱 Pixel Cat", hero_menu, checkable=True)
        self.act_dev = QAction("💻 Pixel Dev", hero_menu, checkable=True)
        hero_group.addAction(self.act_cat)
        hero_group.addAction(self.act_dev)

        is_dev = self.overlay.config.character == HeroCharacter.PIXEL_DEV.value
        self.act_dev.setChecked(is_dev)
        self.act_cat.setChecked(not is_dev)

        self.act_cat.triggered.connect(lambda: self.overlay.set_character(HeroCharacter.PIXEL_CAT))
        self.act_dev.triggered.connect(lambda: self.overlay.set_character(HeroCharacter.PIXEL_DEV))
        hero_menu.addAction(self.act_cat)
        hero_menu.addAction(self.act_dev)

        # Stealth & audio toggles
        self.act_sound = QAction("🔊 8-bit Sound FX", self.menu, checkable=True)
        self.act_sound.setChecked(self.overlay.config.sound_enabled)
        self.act_sound.toggled.connect(self.overlay.set_sound_enabled)

        self.act_stealth_hud = QAction("🕶️ Stealth HUD (Hide Score)", self.menu, checkable=True)
        self.act_stealth_hud.setChecked(self.overlay.config.stealth_hud)
        self.act_stealth_hud.toggled.connect(self.overlay.set_stealth_hud)

        self.act_auto_chill = QAction("🛡️ Auto-Pause When Typing/Switching Apps", self.menu, checkable=True)
        self.act_auto_chill.setChecked(self.overlay.config.auto_chill_on_work)
        self.act_auto_chill.toggled.connect(self.overlay.set_auto_chill_on_work)

        self.menu.addAction(self.act_sound)
        self.menu.addAction(self.act_stealth_hud)
        self.menu.addAction(self.act_auto_chill)
        self.menu.addSeparator()

        act_reset = QAction("🏆 Reset High Score", self.menu)
        act_reset.triggered.connect(self.overlay.reset_high_score)
        self.menu.addAction(act_reset)

        act_quit = QAction("✖ Quit Taskbar Runner", self.menu)
        act_quit.triggered.connect(self._quit)
        self.menu.addAction(act_quit)

    def _sync_mode_ui(self, mode_val: str) -> None:
        mode = GameMode(mode_val)
        self.act_play.setChecked(mode == GameMode.PLAY)
        self.act_chill.setChecked(mode == GameMode.CHILL)
        self.act_boss.setChecked(mode == GameMode.BOSS_HIDDEN)
        if mode == GameMode.BOSS_HIDDEN:
            self.tray.setIcon(self._stealth_icon)
            self.tray.setToolTip("System Monitor")
        else:
            self.tray.setIcon(self._normal_icon)
            self.tray.setToolTip("Taskbar Runner — Alt+G: Play | Esc: Boss Hide")

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            cur = self.overlay.engine.mode
            nxt = GameMode.CHILL if cur == GameMode.PLAY else GameMode.PLAY
            self.overlay.set_mode_from_ui(nxt)

    def _quit(self) -> None:
        self.hide()
        self.overlay.shutdown()

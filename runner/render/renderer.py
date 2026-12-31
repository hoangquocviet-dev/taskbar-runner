"""Crisp 60fps QPainter pixel-art renderer for Taskbar Runner."""

from __future__ import annotations

import math
from typing import Dict, List

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

from runner.game.engine import TaskbarGameEngine
from runner.game.world_types import GameMode, HeroCharacter, PlatformKind
from runner.render import sprites


def _draw_pixel_matrix(
    painter: QPainter,
    matrix: List[str],
    palette: Dict[str, str],
    x: float,
    y: float,
    pixel_size: float,
    flip_x: bool = False,
) -> None:
    rows = len(matrix)
    cols = len(matrix[0]) if rows else 0
    for r_idx, row in enumerate(matrix):
        for c_idx, ch in enumerate(row):
            col_hex = palette.get(ch)
            if not col_hex:
                continue
            draw_c = (cols - 1 - c_idx) if flip_x else c_idx
            painter.fillRect(
                QRectF(x + draw_c * pixel_size, y + r_idx * pixel_size, pixel_size + 0.2, pixel_size + 0.2),
                QColor(col_hex),
            )


class TaskbarRenderer:
    """Renders real taskbar app highlights, pixel hero, collectibles, enemies, particles, and stealth HUD."""

    def __init__(self) -> None:
        self._hud_font = QFont("Consolas", 9, QFont.Weight.Bold)
        self._popup_font = QFont("Consolas", 8, QFont.Weight.Bold)
        self._box_font = QFont("Consolas", 11, QFont.Weight.Bold)

    def render(self, painter: QPainter, engine: TaskbarGameEngine, width: int, height: int) -> None:
        if engine.mode == GameMode.BOSS_HIDDEN or engine.snapshot.taskbar_hidden:
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # 1. Subtle interactive platform edge highlights on real Taskbar icons (PLAY mode only!)
        if engine.mode == GameMode.PLAY:
            self._draw_taskbar_block_accents(painter, engine)
            self._draw_mystery_boxes(painter, engine)
            self._draw_coins(painter, engine)
            self._draw_enemies(painter, engine)
            self._draw_finish_flag(painter, engine)

        # 2. Hero character (always visible in CHILL & PLAY)
        self._draw_hero(painter, engine)

        # 3. Particles & floating score popups
        self._draw_particles_and_popups(painter, engine)

        # 4. Ultra-minimal stealth HUD (hidden when stealth_hud=True)
        if not engine.config.stealth_hud:
            self._draw_hud(painter, engine)

    def _draw_taskbar_block_accents(self, painter: QPainter, engine: TaskbarGameEngine) -> None:
        color_map = {
            PlatformKind.SYSTEM_PAD: QColor(148, 163, 184, 95),
            PlatformKind.PINNED_BLOCK: QColor(203, 213, 225, 130),
            PlatformKind.RUNNING_SPRING: QColor(56, 189, 248, 220),
            PlatformKind.ACTIVE_HOME: QColor(250, 204, 21, 235),
            PlatformKind.ALERT_PING: QColor(251, 113, 133, 240),
        }
        for blk in engine.snapshot.blocks:
            r = blk.rect
            bump_y = 3.0 * blk.bounce_anim
            col = color_map.get(blk.kind, QColor(203, 213, 225, 120))
            # Crisp 3px glowing top bar aligned right on top of the real app icon
            painter.fillRect(QRectF(r.left, r.top + bump_y, r.width, 3.0), col)
            if blk.kind == PlatformKind.RUNNING_SPRING:
                # Tiny spring chevrons under the top edge so user knows running apps bounce!
                painter.fillRect(QRectF(r.cx - 4.0, r.top + 3.0 + bump_y, 8.0, 2.0), QColor(125, 211, 252, 185))
            elif blk.kind == PlatformKind.ALERT_PING:
                # Pulsing red notification dot
                pulse = 0.55 + 0.45 * math.sin(engine._time * 8.0)
                dot_col = QColor(251, 113, 133, int(255 * pulse))
                painter.fillRect(QRectF(r.right - 6.0, r.top - 5.0, 5.0, 5.0), dot_col)

    def _draw_mystery_boxes(self, painter: QPainter, engine: TaskbarGameEngine) -> None:
        painter.setFont(self._box_font)
        for box in engine.boxes:
            r = box.rect
            if box.hit:
                fill = QColor("#64748B")
                border = QColor("#334155")
                txt_col = QColor("#CBD5E1")
            else:
                fill = QColor("#F59E0B")
                border = QColor("#78350F")
                txt_col = QColor("#FEF3C7")
            painter.fillRect(QRectF(r.left, r.top, r.width, r.height), fill)
            painter.setPen(QPen(border, 2))
            painter.drawRect(QRectF(r.left + 1, r.top + 1, r.width - 2, r.height - 2))
            painter.setPen(txt_col)
            painter.drawText(QRectF(r.left, r.top, r.width, r.height), Qt.AlignmentFlag.AlignCenter, "-" if box.hit else "?")

    def _draw_coins(self, painter: QPainter, engine: TaskbarGameEngine) -> None:
        for coin in engine.coins:
            bob = math.sin(coin.bob_phase) * 3.0
            cx = coin.x
            cy = coin.y + bob
            if coin.kind == "coffee":
                # Cute pixel coffee cup (speed boost)
                painter.fillRect(QRectF(cx - 5, cy - 4, 10, 10), QColor("#F97316"))
                painter.fillRect(QRectF(cx - 4, cy - 3, 8, 3), QColor("#FED7AA"))
                painter.fillRect(QRectF(cx + 5, cy - 2, 3, 5), QColor("#EA580C"))
                painter.fillRect(QRectF(cx - 3, cy - 8, 2, 3), QColor(255, 255, 255, 190))
                painter.fillRect(QRectF(cx + 1, cy - 9, 2, 3), QColor(255, 255, 255, 190))
            elif coin.kind == "heart":
                # Pixel heart (+1 HP)
                heart_mat = [
                    ".RR.RR.",
                    "RRLRRLR",
                    "RRRRRRR",
                    ".RRRRR.",
                    "..RRR..",
                    "...R...",
                ]
                _draw_pixel_matrix(
                    painter,
                    heart_mat,
                    {"R": "#F43F5E", "L": "#FDA4AF"},
                    cx - 7.0,
                    cy - 6.0,
                    pixel_size=2.0,
                )
            elif coin.kind == "shield":
                # Pixel cyan shield (1-hit absorb)
                shield_mat = [
                    ".BBBBB.",
                    "BLWWBBB",
                    "BLWBBBB",
                    "BBBBBBB",
                    ".BBBBB.",
                    "..BBB..",
                    "...B...",
                ]
                _draw_pixel_matrix(
                    painter,
                    shield_mat,
                    {"B": "#38BDF8", "L": "#7DD3FC", "W": "#E0F2FE"},
                    cx - 7.0,
                    cy - 7.0,
                    pixel_size=2.0,
                )
            else:
                # Golden spinning pixel coin
                spin_w = max(3.0, abs(math.cos(coin.bob_phase * 0.9)) * 10.0)
                painter.fillRect(QRectF(cx - spin_w * 0.5, cy - 6.0, spin_w, 12.0), QColor("#FACC15"))
                painter.setPen(QPen(QColor("#A16207"), 1.5))
                painter.drawRect(QRectF(cx - spin_w * 0.5, cy - 6.0, spin_w, 12.0))
                if spin_w > 6.0:
                    painter.fillRect(QRectF(cx - 1.0, cy - 3.0, 2.0, 6.0), QColor("#FEF9C3"))

    def _draw_finish_flag(self, painter: QPainter, engine: TaskbarGameEngine) -> None:
        flag = engine.finish_flag
        if flag is None:
            return
        cur_h = max(8.0, flag.height * max(0.15, flag.raise_anim))
        top_y = flag.ground_y - cur_h
        # Pole base & shaft
        painter.fillRect(QRectF(flag.x - 4.0, flag.ground_y - 4.0, 10.0, 4.0), QColor("#475569"))
        painter.fillRect(QRectF(flag.x - 1.0, top_y, 3.0, cur_h), QColor("#E2E8F0"))
        # Golden finial cap
        painter.fillRect(QRectF(flag.x - 3.0, top_y - 4.0, 7.0, 5.0), QColor("#FACC15"))
        # Waving pennant
        wave = 1.5 * math.sin(engine._time * 8.0)
        pennant_col = QColor("#FACC15") if flag.reached else QColor("#22C55E")
        accent_col = QColor("#FEF08A") if flag.reached else QColor("#86EFAC")
        painter.fillRect(QRectF(flag.x + 2.0, top_y + 2.0, 18.0, 12.0), pennant_col)
        painter.fillRect(QRectF(flag.x + 18.0, top_y + 4.0 + wave * 0.5, 6.0, 8.0), pennant_col)
        painter.fillRect(QRectF(flag.x + 5.0, top_y + 5.0, 9.0, 3.0), accent_col)

    def _draw_enemies(self, painter: QPainter, engine: TaskbarGameEngine) -> None:
        for enemy in engine.enemies:
            frame_idx = int(enemy.anim_time * 6.0) % 2
            if enemy.kind == "deadline":
                mat = sprites.DEADLINE_SPRITE_1 if frame_idx == 0 else sprites.DEADLINE_SPRITE_2
                pal = sprites.DEADLINE_PALETTE
            else:
                mat = sprites.BUG_SPRITE_1 if frame_idx == 0 else sprites.BUG_SPRITE_2
                pal = sprites.BUG_PALETTE
            flip = enemy.vx < 0
            if not enemy.alive:
                # Squished flat on stomp
                painter.fillRect(QRectF(enemy.x, enemy.y + enemy.height - 5.0, enemy.width, 5.0), QColor("#A855F7"))
            else:
                _draw_pixel_matrix(painter, mat, pal, enemy.x, enemy.y, pixel_size=2.0, flip_x=flip)

    def _draw_hero(self, painter: QPainter, engine: TaskbarGameEngine) -> None:
        hero = engine.hero
        # Blink during brief invulnerability
        if hero.invuln_timer > 0.0 and int(hero.invuln_timer * 14.0) % 2 == 0:
            return

        if engine.character == HeroCharacter.PIXEL_DEV:
            pal = sprites.DEV_PALETTE
            run1, run2, jump_m, nap_m = sprites.DEV_RUN_1, sprites.DEV_RUN_2, sprites.DEV_JUMP, sprites.DEV_NAP
        else:
            pal = sprites.CAT_PALETTE
            run1, run2, jump_m, nap_m = sprites.CAT_RUN_1, sprites.CAT_RUN_2, sprites.CAT_JUMP, sprites.CAT_NAP

        if not hero.on_ground:
            mat = jump_m
        elif engine.mode == GameMode.CHILL and hero.chill_state == "nap" and abs(hero.vx) < 2.0:
            mat = nap_m
        elif abs(hero.vx) > 8.0:
            mat = run1 if (int(hero.anim_time * 10.0) % 2 == 0) else run2
        else:
            mat = run1

        # Ground contact shadow
        painter.fillRect(
            QRectF(hero.x + 4.0, hero.y + hero.height - 2.0, hero.width - 8.0, 2.5),
            QColor(0, 0, 0, 95),
        )
        # Coffee speed-boost trail pixels behind hero
        if hero.speed_boost_timer > 0.0 and abs(hero.vx) > 20.0:
            trail_dir = -1.0 if hero.vx > 0 else 1.0
            for idx, (ox, oy, sz) in enumerate(((4.0, 6.0, 4.0), (9.0, 11.0, 3.0), (14.0, 15.0, 3.0))):
                alpha = 180 - idx * 45
                painter.fillRect(
                    QRectF(
                        hero.x + (hero.width * 0.5) + trail_dir * (10.0 + ox),
                        hero.y + oy + math.sin(engine._time * 24.0 + idx) * 1.5,
                        sz,
                        sz,
                    ),
                    QColor(249, 115, 22, alpha),
                )
        _draw_pixel_matrix(painter, mat, pal, hero.x, hero.y, pixel_size=2.0, flip_x=(hero.facing < 0))

        # Cyan shield halo border when Shield power-up is active
        if hero.shield_active:
            pulse = 0.65 + 0.35 * math.sin(engine._time * 6.0)
            painter.setPen(QPen(QColor(56, 189, 248, int(220 * pulse)), 1.5))
            painter.drawRect(QRectF(hero.x - 2.0, hero.y - 2.0, hero.width + 4.0, hero.height + 4.0))

        # Tiny 'zZz' floating when napping in CHILL mode
        if engine.mode == GameMode.CHILL and hero.chill_state == "nap" and abs(hero.vx) < 2.0:
            painter.setFont(self._popup_font)
            painter.setPen(QColor(226, 232, 240, 200))
            bob = math.sin(engine._time * 2.5) * 3.0
            painter.drawText(QPointF(hero.x + hero.width + 2.0, hero.y + 4.0 + bob), "z")

    def _draw_particles_and_popups(self, painter: QPainter, engine: TaskbarGameEngine) -> None:
        for p in engine.particles:
            alpha = max(0, min(255, int(255 * (p.life / max(0.01, p.max_life)))))
            col = QColor(p.color)
            col.setAlpha(alpha)
            painter.fillRect(QRectF(p.x, p.y, p.size, p.size), col)

        painter.setFont(self._popup_font)
        for ft in engine.popups:
            alpha = max(0, min(255, int(255 * (ft.life / max(0.01, ft.max_life)))))
            shadow = QColor(15, 23, 42, alpha)
            col = QColor(ft.color)
            col.setAlpha(alpha)
            painter.setPen(shadow)
            painter.drawText(QPointF(ft.x + 1.0, ft.y + 1.0), ft.text)
            painter.setPen(col)
            painter.drawText(QPointF(ft.x, ft.y), ft.text)

    def _draw_hud(self, painter: QPainter, engine: TaskbarGameEngine) -> None:
        # Ultra-compact pill parked just left of the System Tray clock
        if engine.mode == GameMode.CHILL:
            hud_w = 186.0
            hud_h = 20.0
            x = max(8.0, engine.snapshot.play_right - hud_w - 6.0)
            y = 10.0
            painter.fillRect(QRectF(x, y, hud_w, hud_h), QColor(15, 23, 42, 145))
            painter.setPen(QPen(QColor(148, 163, 184, 130), 1))
            painter.drawRect(QRectF(x, y, hud_w, hud_h))
            painter.setFont(self._hud_font)
            painter.setPen(QColor("#CBD5E1"))
            painter.drawText(
                QRectF(x + 6, y, hud_w - 12, hud_h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                "CHILL | Alt+G: Play",
            )
            return

        if engine.game_over:
            hud_w = 324.0
            hud_h = 22.0
            x = max(8.0, engine.snapshot.play_right - hud_w - 6.0)
            y = 8.0
            painter.fillRect(QRectF(x, y, hud_w, hud_h), QColor(69, 10, 10, 215))
            painter.setPen(QPen(QColor(248, 113, 113, 220), 1))
            painter.drawRect(QRectF(x, y, hud_w, hud_h))
            painter.setFont(self._hud_font)
            painter.setPen(QColor("#FEE2E2"))
            label = f"GAME OVER | {engine.score:04d} | HI {engine.high_score:04d} | Space: Choi lai"
            painter.drawText(QRectF(x + 6, y, hud_w - 12, hud_h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
            return

        hud_w = 376.0
        hud_h = 22.0
        x = max(8.0, engine.snapshot.play_right - hud_w - 6.0)
        y = 8.0
        painter.fillRect(QRectF(x, y, hud_w, hud_h), QColor(15, 23, 42, 195))
        painter.setPen(QPen(QColor(56, 189, 248, 190), 1))
        painter.drawRect(QRectF(x, y, hud_w, hud_h))

        painter.setFont(self._hud_font)
        painter.setPen(QColor("#F8FAFC"))
        combo_txt = f" x{engine.combo}" if engine.combo > 1 else ""
        goal_txt = "CO DICH!" if engine.finish_flag is not None else f"XU {engine.stage_coins_collected}/{engine.stage_coins_total}"
        shield_txt = "+S" if engine.hero.shield_active else ""
        label = (
            f"HP:{engine.hearts}/3{shield_txt} | S{engine.stage} | {goal_txt}"
            f" | {engine.score:04d}{combo_txt} | HI {engine.high_score:04d} | Esc"
        )
        painter.drawText(QRectF(x + 6, y, hud_w - 12, hud_h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)

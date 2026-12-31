"""Main 60fps Taskbar Runner game engine managing CHILL, PLAY, and BOSS_HIDDEN modes."""

from __future__ import annotations

import math
import random
from typing import Callable, List, Optional

from runner.config import AppConfig
from runner.game.level_sync import LevelSynchronizer
from runner.game.physics import step_hero_physics
from runner.game.sfx import ChiptuneSfx
from runner.game.world_types import (
    AppBlock,
    CoinEntity,
    EnemyEntity,
    FloatingText,
    GameMode,
    HeroCharacter,
    HeroState,
    MysteryBox,
    Particle,
    PlatformKind,
    TaskbarSnapshot,
)


class TaskbarGameEngine:
    """Self-contained simulation loop for Taskbar Runner."""

    def __init__(
        self,
        config: AppConfig,
        initial_snapshot: TaskbarSnapshot,
        on_high_score: Optional[Callable[[int], None]] = None,
    ) -> None:
        self.config = config
        self.snapshot = initial_snapshot
        self.syncer = LevelSynchronizer()
        self.sfx = ChiptuneSfx(enabled=config.sound_enabled)
        self._on_high_score = on_high_score

        self.mode: GameMode = GameMode.CHILL
        self.character: HeroCharacter = HeroCharacter(config.character)
        self.score: int = 0
        self.combo: int = 0
        self.high_score: int = int(config.high_score)

        self.hero = HeroState(
            x=max(initial_snapshot.play_left + 40.0, initial_snapshot.screen_width * 0.18),
            y=initial_snapshot.ground_y - 24.0,
        )
        self.coins: List[CoinEntity] = []
        self.boxes: List[MysteryBox] = []
        self.enemies: List[EnemyEntity] = []
        self.particles: List[Particle] = []
        self.popups: List[FloatingText] = []

        self._coin_spawn_timer: float = 0.8
        self._enemy_spawn_timer: float = 2.4
        self._box_refresh_timer: float = 1.0
        self._pending_jump_edge: bool = False
        self._time: float = 0.0

    def set_character(self, char: HeroCharacter) -> None:
        self.character = char
        self.config.character = char.value
        self.config.save()

    def set_sound_enabled(self, enabled: bool) -> None:
        self.sfx.enabled = bool(enabled)
        self.config.sound_enabled = bool(enabled)
        self.config.save()

    def set_mode(self, mode: GameMode) -> None:
        if mode == self.mode:
            return
        self.mode = mode
        self._pending_jump_edge = False
        if mode == GameMode.PLAY:
            # Ensure playable collectibles exist immediately upon entering PLAY
            if len(self.coins) < 4:
                self._spawn_coin_cluster()
            if len(self.boxes) == 0:
                self._refresh_mystery_boxes()
            self._spawn_popup(self.hero.x, self.hero.y - 12.0, "PLAY!", "#5CE1E6")
        elif mode == GameMode.CHILL:
            self.hero.vx = 0.0
            self.hero.chill_timer = 1.8
            self.enemies.clear()
        elif mode == GameMode.BOSS_HIDDEN:
            self.hero.vx = 0.0
            self.hero.vy = 0.0

    def notify_jump_pressed(self) -> None:
        self._pending_jump_edge = True

    def reset_high_score(self) -> None:
        self.high_score = 0
        self.score = 0
        self.combo = 0
        self.config.high_score = 0
        self.config.save()

    def _add_score(self, points: int, x: float, y: float, label: Optional[str] = None, color: str = "#FFE066") -> None:
        self.score += points
        if self.score > self.high_score:
            self.high_score = self.score
            self.config.high_score = self.high_score
            if self._on_high_score is not None:
                self._on_high_score(self.high_score)
            else:
                self.config.save()
        self._spawn_popup(x, y, label or f"+{points}", color)

    def _spawn_popup(self, x: float, y: float, text: str, color: str = "#FFE066") -> None:
        self.popups.append(FloatingText(x=x, y=y, text=text, color=color, life=0.85, max_life=0.85))

    def _spawn_particles(self, x: float, y: float, color: str, count: int = 8) -> None:
        for _ in range(count):
            ang = random.uniform(-math.pi, 0.0)
            spd = random.uniform(45.0, 145.0)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd - 35.0,
                    color=color,
                    size=random.choice((2.5, 3.0, 4.0)),
                    life=random.uniform(0.28, 0.52),
                    max_life=0.52,
                )
            )

    def update(self, snapshot: TaskbarSnapshot, dt: float, move_dir: int = 0, jump_held: bool = False) -> None:
        """Advance simulation by one frame (dt in seconds)."""
        dt = max(0.001, min(0.05, float(dt)))
        self._time += dt

        self.snapshot, newly_alerted = self.syncer.sync(snapshot, self.hero)

        # Decay block bounce animations
        for blk in self.snapshot.blocks:
            if blk.bounce_anim > 0.0:
                blk.bounce_anim = max(0.0, blk.bounce_anim - dt * 3.8)

        if self.mode == GameMode.BOSS_HIDDEN or self.snapshot.taskbar_hidden:
            return

        # React to new app notifications (e.g. Zalo/Teams/Slack unread badge) in PLAY mode
        if self.mode == GameMode.PLAY and newly_alerted:
            for blk in newly_alerted[:2]:
                self._spawn_alert_event(blk)

        if self.mode == GameMode.CHILL:
            self._update_chill(dt)
        else:
            self._update_play(dt, move_dir, jump_held)

        # Update particles & floating texts
        for p in self.particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vy += 420.0 * dt
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0.0]

        for ft in self.popups:
            ft.y -= 28.0 * dt
            ft.life -= dt
        self.popups = [ft for ft in self.popups if ft.life > 0.0]

    def _update_chill(self, dt: float) -> None:
        """Relaxed idle behavior while the user works: gentle stroll or napping on the active app icon."""
        self.hero.chill_timer -= dt
        active_blk = next((b for b in self.snapshot.blocks if b.kind == PlatformKind.ACTIVE_HOME), None)

        if self.hero.chill_timer <= 0.0:
            if active_blk is not None and random.random() < 0.55:
                self.hero.chill_state = "nap"
                self.hero.chill_timer = random.uniform(4.0, 8.0)
            else:
                self.hero.chill_state = random.choice(("walk", "sit", "walk"))
                self.hero.chill_dir = random.choice((-1, 1))
                self.hero.chill_timer = random.uniform(2.5, 5.5)

        move_dir = 0
        jump_press = False
        if self.hero.chill_state == "nap" and active_blk is not None:
            target_x = active_blk.rect.cx - self.hero.width * 0.5
            dx = target_x - self.hero.x
            if abs(dx) > 10.0:
                move_dir = 1 if dx > 0 else -1
                if abs(dx) < 34.0 and self.hero.on_ground and self.hero.y + self.hero.height > active_blk.rect.top + 4.0:
                    jump_press = True
            else:
                move_dir = 0
        elif self.hero.chill_state == "walk":
            if self.hero.x <= self.snapshot.play_left + 16.0:
                self.hero.chill_dir = 1
            elif self.hero.x >= self.snapshot.play_right - self.hero.width - 16.0:
                self.hero.chill_dir = -1
            move_dir = self.hero.chill_dir

        # Walk gently in chill mode (half speed)
        step_hero_physics(self.hero, self.snapshot, [], dt, move_dir, jump_held=False, jump_just_pressed=jump_press)
        if abs(self.hero.vx) > 72.0:
            self.hero.vx = 72.0 if self.hero.vx > 0 else -72.0

    def _update_play(self, dt: float, move_dir: int, jump_held: bool) -> None:
        jump_edge = self._pending_jump_edge
        self._pending_jump_edge = False

        events = step_hero_physics(
            self.hero,
            self.snapshot,
            self.boxes,
            dt,
            move_dir=move_dir,
            jump_held=jump_held,
            jump_just_pressed=jump_edge,
        )

        if events.jumped:
            self.sfx.play("jump")
            self._spawn_particles(self.hero.x + self.hero.width * 0.5, self.hero.y + self.hero.height, "#CBD5E1", count=4)

        if events.bounced_block is not None:
            self.sfx.play("bounce")
            blk = events.bounced_block
            self._spawn_particles(blk.rect.cx, blk.rect.top, "#38BDF8", count=9)
            short_name = (blk.name or "APP").split()[0][:10]
            self._spawn_popup(blk.rect.cx - 14.0, blk.rect.top - 16.0, f"BOUNCE {short_name}!", "#38BDF8")

        for box in events.hit_boxes:
            self.sfx.play("box")
            self._spawn_particles(box.x + box.size * 0.5, box.y, "#FBBF24", count=10)
            bonus = 25 + min(50, self.combo * 5)
            self._add_score(bonus, box.x, box.y - 10.0, f"+{bonus} BONUS", "#FBBF24")
            # Pop a bonus coffee cup above the box
            self.coins.append(CoinEntity(x=box.x + box.size * 0.5, y=max(18.0, box.y - 22.0), value=20, kind="coffee"))

        # Update mystery box bump timers
        for box in self.boxes:
            if box.bump_timer > 0.0:
                box.bump_timer = max(0.0, box.bump_timer - dt * 4.5)

        # Collect coins & coffee
        h_rect = self.hero.rect
        for coin in self.coins:
            coin.bob_phase += dt * 4.5
            if not coin.collected and h_rect.intersects(coin.rect):
                coin.collected = True
                self.sfx.play("coin")
                color = "#FDE047" if coin.kind == "coin" else "#F97316"
                self._spawn_particles(coin.x, coin.y, color, count=6)
                lbl = f"+{coin.value} CA PHE" if coin.kind == "coffee" else f"+{coin.value}"
                self._add_score(coin.value, coin.x - 8.0, coin.y - 10.0, lbl, color)
        self.coins = [c for c in self.coins if not c.collected]

        # Update & resolve enemies (Bug / Deadline)
        for enemy in self.enemies:
            enemy.anim_time += dt
            if not enemy.alive:
                enemy.squish_timer -= dt
                continue
            enemy.x += enemy.vx * dt
            enemy.y = self.snapshot.ground_y - enemy.height
            if enemy.x <= self.snapshot.play_left + 4.0:
                enemy.x = self.snapshot.play_left + 4.0
                enemy.vx = abs(enemy.vx)
            elif enemy.x + enemy.width >= self.snapshot.play_right - 4.0:
                enemy.x = self.snapshot.play_right - 4.0 - enemy.width
                enemy.vx = -abs(enemy.vx)

            if h_rect.intersects(enemy.rect):
                # Stomp check: hero falling onto top half of enemy
                hero_bottom = h_rect.bottom
                if self.hero.vy > 0.0 and hero_bottom <= enemy.rect.cy + 7.0:
                    enemy.alive = False
                    enemy.squish_timer = 0.35
                    self.hero.vy = -310.0
                    self.combo += 1
                    pts = 30 * min(4, self.combo)
                    self.sfx.play("stomp")
                    col = "#FB7185" if enemy.kind == "deadline" else "#A78BFA"
                    self._spawn_particles(enemy.rect.cx, enemy.rect.cy, col, count=11)
                    tag = "DEADLINE CLEAR!" if enemy.kind == "deadline" else f"BUG FIXED x{self.combo}"
                    self._add_score(pts, enemy.x - 14.0, enemy.y - 12.0, f"{tag} +{pts}", col)
                elif self.hero.invuln_timer <= 0.0:
                    # Gentle office-friendly knockback (no disruptive Game Over dialog)
                    self.combo = 0
                    self.hero.invuln_timer = 1.4
                    self.hero.vy = -240.0
                    self.hero.vx = -170.0 if self.hero.rect.cx < enemy.rect.cx else 170.0
                    self.sfx.play("hurt")
                    self._spawn_particles(self.hero.rect.cx, self.hero.rect.cy, "#F87171", count=8)
                    self._spawn_popup(self.hero.x - 6.0, self.hero.y - 12.0, "OOPS!", "#F87171")

        self.enemies = [e for e in self.enemies if e.alive or e.squish_timer > 0.0]

        # Spawners
        self._coin_spawn_timer -= dt
        if self._coin_spawn_timer <= 0.0:
            if len(self.coins) < 8:
                self._spawn_coin_cluster()
            self._coin_spawn_timer = random.uniform(3.2, 5.5)

        self._enemy_spawn_timer -= dt
        if self._enemy_spawn_timer <= 0.0:
            alive_count = sum(1 for e in self.enemies if e.alive)
            if alive_count < 3:
                self._spawn_enemy()
            self._enemy_spawn_timer = random.uniform(4.0, 6.8)

        self._box_refresh_timer -= dt
        if self._box_refresh_timer <= 0.0:
            if len([b for b in self.boxes if not b.hit]) < 2:
                self._refresh_mystery_boxes()
            self._box_refresh_timer = 8.0

    def _spawn_coin_cluster(self) -> None:
        span_l = self.snapshot.play_left + 32.0
        span_r = max(span_l + 60.0, self.snapshot.play_right - 48.0)
        # Prefer spawning arcs right above real app blocks if available
        if self.snapshot.blocks and random.random() < 0.7:
            blk = random.choice(self.snapshot.blocks)
            cx = blk.rect.cx
            base_y = max(24.0, blk.rect.top - 48.0)
        else:
            cx = random.uniform(span_l, span_r)
            base_y = max(28.0, self.snapshot.ground_y - random.uniform(52.0, 88.0))

        for i in (-1, 0, 1):
            x = max(span_l, min(span_r, cx + i * 22.0))
            y = max(18.0, base_y - (10.0 if i == 0 else 0.0))
            self.coins.append(CoinEntity(x=x, y=y, value=10, bob_phase=random.uniform(0.0, 6.28)))

    def _spawn_enemy(self) -> None:
        # Spawn away from the hero so it never feels unfair
        play_mid = (self.snapshot.play_left + self.snapshot.play_right) * 0.5
        if self.hero.x < play_mid:
            x = max(self.snapshot.play_left + 40.0, self.snapshot.play_right - 56.0)
            vx = -random.uniform(58.0, 92.0)
        else:
            x = self.snapshot.play_left + 24.0
            vx = random.uniform(58.0, 92.0)
        kind = "deadline" if random.random() < 0.30 else "bug"
        self.enemies.append(EnemyEntity(x=x, y=self.snapshot.ground_y - 18.0, vx=vx, kind=kind))

    def _refresh_mystery_boxes(self) -> None:
        # Place up to 3 '?' boxes neatly above real taskbar app icons
        self.boxes = [b for b in self.boxes if not b.hit]
        candidates = [b for b in self.snapshot.blocks if b.kind != PlatformKind.SYSTEM_PAD]
        random.shuffle(candidates)
        for blk in candidates:
            if len(self.boxes) >= 3:
                break
            bx = blk.rect.cx - 10.0
            by = max(24.0, blk.rect.top - 58.0)
            if any(abs(existing.x - bx) < 75.0 for existing in self.boxes):
                continue
            self.boxes.append(MysteryBox(x=bx, y=by, source_block_id=blk.block_id))

    def _spawn_alert_event(self, blk: AppBlock) -> None:
        """Spawn a bonus ping event directly over a newly notified app (Zalo/Teams/Slack)."""
        self._spawn_popup(blk.rect.cx - 18.0, max(16.0, blk.rect.top - 26.0), "PING BONUS!", "#FB7185")
        self._spawn_particles(blk.rect.cx, blk.rect.top, "#FB7185", count=10)
        self.coins.append(CoinEntity(x=blk.rect.cx, y=max(20.0, blk.rect.top - 42.0), value=30, kind="coffee"))
        if sum(1 for e in self.enemies if e.alive) < 4:
            self.enemies.append(
                EnemyEntity(
                    x=max(self.snapshot.play_left + 12.0, blk.rect.cx - 10.0),
                    y=self.snapshot.ground_y - 18.0,
                    vx=random.choice((-78.0, 78.0)),
                    kind="deadline",
                )
            )

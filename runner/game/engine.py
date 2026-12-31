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
    FinishFlag,
    FloatingText,
    GameMode,
    HeroCharacter,
    HeroState,
    MysteryBox,
    Particle,
    PlatformKind,
    TaskbarSnapshot,
)


MAX_HEARTS = 3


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
        self.stage: int = 1
        self.hearts: int = MAX_HEARTS
        self.game_over: bool = False
        self.stage_coins_total: int = 0
        self.stage_coins_collected: int = 0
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
        self.finish_flag: Optional[FinishFlag] = None
        self.particles: List[Particle] = []
        self.popups: List[FloatingText] = []

        self._stage_initialized: bool = False
        self._stage_clear_timer: float = 0.0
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
            if not self._stage_initialized:
                self._setup_stage(self.stage)
            else:
                self._spawn_popup(self.hero.x, self.hero.y - 12.0, f"STAGE {self.stage}!", "#5CE1E6")
        elif mode == GameMode.CHILL:
            self.hero.vx = 0.0
            self.hero.chill_timer = 1.8
        elif mode == GameMode.BOSS_HIDDEN:
            self.hero.vx = 0.0
            self.hero.vy = 0.0

    def notify_jump_pressed(self) -> None:
        self._pending_jump_edge = True

    def restart_run(self) -> None:
        """Restart cleanly from Stage 1 with full hearts (triggered by Space on Game Over)."""
        self.stage = 1
        self.hearts = MAX_HEARTS
        self.score = 0
        self.combo = 0
        self.game_over = False
        self.hero.shield_active = False
        self.hero.speed_boost_timer = 0.0
        self.hero.invuln_timer = 0.8
        self.hero.vx = 0.0
        self.hero.vy = 0.0
        self._setup_stage(1)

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

        if self.game_over:
            if jump_edge:
                self.restart_run()
            return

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
        elif events.double_jumped:
            self.sfx.play("jump")
            self._spawn_particles(self.hero.x + self.hero.width * 0.5, self.hero.y + self.hero.height, "#F8FAFC", count=7)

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
            # Pop a power-up above the '?' box: Heart if hurt, Shield if unshielded, else Speed Coffee
            if self.hearts < MAX_HEARTS and random.random() < 0.55:
                drop_kind = "heart"
            elif not self.hero.shield_active and random.random() < 0.45:
                drop_kind = "shield"
            else:
                drop_kind = "coffee"
            self.coins.append(
                CoinEntity(
                    x=box.x + box.size * 0.5,
                    y=max(18.0, box.y - 22.0),
                    value=20,
                    kind=drop_kind,
                    is_stage_coin=False,
                )
            )

        # Update mystery box bump timers
        for box in self.boxes:
            if box.bump_timer > 0.0:
                box.bump_timer = max(0.0, box.bump_timer - dt * 4.5)

        # Collect coins & power-ups (coffee speed boost / heart heal / shield)
        h_rect = self.hero.rect
        for coin in self.coins:
            coin.bob_phase += dt * 4.5
            if not coin.collected and h_rect.intersects(coin.rect):
                coin.collected = True
                if coin.is_stage_coin:
                    self.stage_coins_collected += 1
                self.sfx.play("coin")
                if coin.kind == "coffee":
                    self.hero.speed_boost_timer = 6.0
                    self._spawn_particles(coin.x, coin.y, "#F97316", count=8)
                    self._add_score(coin.value, coin.x - 12.0, coin.y - 10.0, "TURBO CA PHE!", "#F97316")
                elif coin.kind == "heart":
                    if self.hearts < MAX_HEARTS:
                        self.hearts += 1
                    self._spawn_particles(coin.x, coin.y, "#FB7185", count=8)
                    self._add_score(coin.value, coin.x - 8.0, coin.y - 10.0, "+1 TIM!", "#FB7185")
                elif coin.kind == "shield":
                    self.hero.shield_active = True
                    self._spawn_particles(coin.x, coin.y, "#38BDF8", count=9)
                    self._add_score(coin.value, coin.x - 10.0, coin.y - 10.0, "KHIEN +1!", "#38BDF8")
                else:
                    self._spawn_particles(coin.x, coin.y, "#FDE047", count=6)
                    self._add_score(coin.value, coin.x - 8.0, coin.y - 10.0, f"+{coin.value}", "#FDE047")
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
                    self.hero.jumps_remaining = 1
                    self.combo += 1
                    pts = 30 * min(4, self.combo)
                    self.sfx.play("stomp")
                    col = "#FB7185" if enemy.kind == "deadline" else "#A78BFA"
                    self._spawn_particles(enemy.rect.cx, enemy.rect.cy, col, count=11)
                    tag = "DEADLINE CLEAR!" if enemy.kind == "deadline" else f"BUG FIXED x{self.combo}"
                    self._add_score(pts, enemy.x - 14.0, enemy.y - 12.0, f"{tag} +{pts}", col)
                elif self.hero.invuln_timer <= 0.0:
                    self.hero.invuln_timer = 1.5
                    self.hero.vy = -240.0
                    self.hero.vx = -170.0 if self.hero.rect.cx < enemy.rect.cx else 170.0
                    if self.hero.shield_active:
                        self.hero.shield_active = False
                        self.sfx.play("bounce")
                        self._spawn_particles(self.hero.rect.cx, self.hero.rect.cy, "#38BDF8", count=10)
                        self._spawn_popup(self.hero.x - 12.0, self.hero.y - 12.0, "KHIEN DO!", "#38BDF8")
                    else:
                        self.combo = 0
                        self.hearts = max(0, self.hearts - 1)
                        self.sfx.play("hurt")
                        self._spawn_particles(self.hero.rect.cx, self.hero.rect.cy, "#F87171", count=9)
                        if self.hearts <= 0:
                            self.game_over = True
                            self.hero.vx = 0.0
                            self.hero.vy = 0.0
                            self._spawn_popup(self.hero.x - 20.0, self.hero.y - 16.0, "GAME OVER!", "#F87171")
                        else:
                            self._spawn_popup(self.hero.x - 6.0, self.hero.y - 12.0, "-1 TIM!", "#F87171")

        self.enemies = [e for e in self.enemies if e.alive or e.squish_timer > 0.0]

        # Stage progression: collect ALL stage coins -> Finish Flag pops up -> touch Flag to clear Stage!
        if self._stage_clear_timer > 0.0:
            self._stage_clear_timer -= dt
            if self._stage_clear_timer <= 0.0:
                self.stage += 1
                self._setup_stage(self.stage)
        elif self._stage_initialized and self.remaining_stage_coins() == 0:
            if self.finish_flag is None:
                play_mid = (self.snapshot.play_left + self.snapshot.play_right) * 0.5
                fx = (self.snapshot.play_right - 34.0) if self.hero.x < play_mid else (self.snapshot.play_left + 26.0)
                self.finish_flag = FinishFlag(x=fx, ground_y=self.snapshot.ground_y)
                self.sfx.play("box")
                self._spawn_particles(fx, self.snapshot.ground_y - 24.0, "#4ADE80", count=12)
                self._spawn_popup(
                    max(self.snapshot.play_left + 12.0, fx - 32.0),
                    self.snapshot.ground_y - 68.0,
                    "CHAM CO DICH!",
                    "#4ADE80",
                )
            else:
                self.finish_flag.raise_anim = min(1.0, self.finish_flag.raise_anim + dt * 3.5)
                if not self.finish_flag.reached and h_rect.intersects(self.finish_flag.rect):
                    self.finish_flag.reached = True
                    clear_bonus = 50 * self.stage
                    self.sfx.play("clear")
                    self._add_score(
                        clear_bonus,
                        max(self.snapshot.play_left + 20.0, self.finish_flag.x - 44.0),
                        max(20.0, self.snapshot.ground_y - 72.0),
                        f"STAGE {self.stage} CLEAR! +{clear_bonus}",
                        "#4ADE80",
                    )
                    self._spawn_particles(self.finish_flag.x, self.snapshot.ground_y - 44.0, "#4ADE80", count=14)
                    self._spawn_particles(self.finish_flag.x, self.snapshot.ground_y - 44.0, "#FACC15", count=12)
                    self.enemies.clear()
                    self._stage_clear_timer = 1.35

    def remaining_stage_coins(self) -> int:
        return sum(1 for c in self.coins if c.is_stage_coin and not c.collected)

    def _setup_stage(self, stage_num: int) -> None:
        """Build a complete, clearable stage across the live taskbar (coins + '?' boxes + enemies)."""
        self._stage_initialized = True
        self._stage_clear_timer = 0.0
        self.finish_flag = None
        self.coins.clear()
        self.boxes.clear()
        self.enemies.clear()

        span_l = self.snapshot.play_left + 36.0
        span_r = max(span_l + 120.0, self.snapshot.play_right - 48.0)
        span_w = span_r - span_l

        # 1. Place '?' Mystery Boxes above real taskbar app icons (or evenly spaced if none)
        box_count = min(4, 2 + (stage_num // 2))
        app_candidates = [b for b in self.snapshot.blocks if b.kind != PlatformKind.SYSTEM_PAD]
        random.shuffle(app_candidates)
        for blk in app_candidates:
            if len(self.boxes) >= box_count:
                break
            bx = max(span_l, min(span_r - 24.0, blk.rect.cx - 10.0))
            by = max(32.0, blk.rect.top - 52.0)
            if any(abs(existing.x - bx) < 88.0 for existing in self.boxes):
                continue
            self.boxes.append(MysteryBox(x=bx, y=by, source_block_id=blk.block_id))

        while len(self.boxes) < min(box_count, 3):
            idx = len(self.boxes) + 1
            bx = span_l + span_w * (idx / (min(box_count, 3) + 1))
            by = max(34.0, self.snapshot.ground_y - 76.0)
            if not any(abs(existing.x - bx) < 75.0 for existing in self.boxes):
                self.boxes.append(MysteryBox(x=bx, y=by))
            else:
                break

        # 2. Place exact set of reachable stage coins spread cleanly across the taskbar
        coin_count = min(14, 5 + stage_num * 2)
        for i in range(coin_count):
            frac = (i + 0.5) / coin_count
            cx = span_l + frac * span_w + random.uniform(-14.0, 14.0)
            cx = max(span_l, min(span_r, cx))
            # Alternate between ground-jump height and slightly higher arc over app icons (always reachable!)
            if i % 3 == 1:
                cy = max(46.0, self.snapshot.ground_y - 68.0)
            else:
                cy = max(62.0, self.snapshot.ground_y - 36.0)
            # Nudge coin slightly if it overlaps a solid '?' box
            for box in self.boxes:
                if box.x - 10.0 <= cx <= box.x + box.size + 10.0 and box.y - 10.0 <= cy <= box.y + box.size + 10.0:
                    cy = max(20.0, box.y - 16.0)
            self.coins.append(
                CoinEntity(
                    x=cx,
                    y=cy,
                    value=10,
                    bob_phase=i * 0.65,
                    kind="coin",
                    is_stage_coin=True,
                )
            )

        self.stage_coins_total = len(self.coins)
        self.stage_coins_collected = 0

        # 3. Spawn patrolling Bugs & Deadlines safely away from the hero
        enemy_count = min(5, 1 + stage_num)
        base_speed = min(128.0, 56.0 + stage_num * 9.0)
        for i in range(enemy_count):
            for _attempt in range(10):
                ex = random.uniform(span_l, span_r - 20.0)
                if abs(ex - self.hero.x) >= 130.0:
                    break
            else:
                ex = span_r - 36.0 if self.hero.x < (span_l + span_r) * 0.5 else span_l + 16.0
            vx = random.choice((-1.0, 1.0)) * random.uniform(base_speed * 0.85, base_speed * 1.15)
            kind = "deadline" if (i % 3 == 2) else "bug"
            self.enemies.append(EnemyEntity(x=ex, y=self.snapshot.ground_y - 18.0, vx=vx, kind=kind))

        self._spawn_popup(
            max(span_l, self.hero.x - 14.0),
            max(22.0, self.hero.y - 18.0),
            f"STAGE {stage_num}",
            "#5CE1E6",
        )

    def _spawn_alert_event(self, blk: AppBlock) -> None:
        """Spawn a bonus ping event directly over a newly notified app (Zalo/Teams/Slack)."""
        self._spawn_popup(blk.rect.cx - 18.0, max(16.0, blk.rect.top - 26.0), "PING BONUS!", "#FB7185")
        self._spawn_particles(blk.rect.cx, blk.rect.top, "#FB7185", count=10)
        self.coins.append(
            CoinEntity(
                x=blk.rect.cx,
                y=max(20.0, blk.rect.top - 42.0),
                value=30,
                kind="coffee",
                is_stage_coin=False,
            )
        )
        if sum(1 for e in self.enemies if e.alive) < 5:
            self.enemies.append(
                EnemyEntity(
                    x=max(self.snapshot.play_left + 12.0, blk.rect.cx - 10.0),
                    y=self.snapshot.ground_y - 18.0,
                    vx=random.choice((-78.0, 78.0)),
                    kind="deadline",
                )
            )

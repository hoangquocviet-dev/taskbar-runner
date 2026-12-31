"""2D platformer physics tuned for smooth, snappy jumping across Windows Taskbar icons."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from runner.game.world_types import AppBlock, HeroState, MysteryBox, PlatformKind, TaskbarSnapshot


GRAVITY = 1320.0
MAX_FALL_SPEED = 560.0
MOVE_ACCEL = 1950.0
AIR_ACCEL = 1350.0
GROUND_FRICTION = 1750.0
AIR_DRAG = 420.0
MAX_RUN_SPEED = 248.0
BOOST_RUN_SPEED = 328.0
JUMP_VELOCITY = -415.0
DOUBLE_JUMP_VELOCITY = -365.0
SPRING_BOUNCE_VELOCITY = -535.0
COYOTE_TIME_SEC = 0.10
JUMP_BUFFER_SEC = 0.11


@dataclass
class PhysicsEvents:
    """Gameplay events emitted by a single physics tick."""

    jumped: bool = False
    double_jumped: bool = False
    bounced_block: Optional[AppBlock] = None
    hit_boxes: List[MysteryBox] = None  # type: ignore[assignment]
    landed: bool = False

    def __post_init__(self) -> None:
        if self.hit_boxes is None:
            self.hit_boxes = []


def step_hero_physics(
    hero: HeroState,
    snapshot: TaskbarSnapshot,
    boxes: List[MysteryBox],
    dt: float,
    move_dir: int,
    jump_held: bool,
    jump_just_pressed: bool,
) -> PhysicsEvents:
    """Advance hero kinematics by dt seconds against live taskbar platforms and mystery boxes."""
    events = PhysicsEvents()
    dt = max(0.001, min(0.05, float(dt)))

    was_on_ground = hero.on_ground

    # Timers
    if hero.on_ground:
        hero.coyote_timer = COYOTE_TIME_SEC
        hero.jumps_remaining = 2
    else:
        hero.coyote_timer = max(0.0, hero.coyote_timer - dt)

    if jump_just_pressed:
        hero.jump_buffer_timer = JUMP_BUFFER_SEC
    else:
        hero.jump_buffer_timer = max(0.0, hero.jump_buffer_timer - dt)

    if hero.invuln_timer > 0.0:
        hero.invuln_timer = max(0.0, hero.invuln_timer - dt)
    if hero.speed_boost_timer > 0.0:
        hero.speed_boost_timer = max(0.0, hero.speed_boost_timer - dt)

    # Horizontal velocity (faster when Coffee Speed Boost is active)
    max_spd = BOOST_RUN_SPEED if hero.speed_boost_timer > 0.0 else MAX_RUN_SPEED
    accel = MOVE_ACCEL if hero.on_ground else AIR_ACCEL
    if move_dir != 0:
        hero.facing = 1 if move_dir > 0 else -1
        hero.vx += move_dir * accel * dt
        hero.vx = max(-max_spd, min(max_spd, hero.vx))
    else:
        drag = GROUND_FRICTION if hero.on_ground else AIR_DRAG
        if abs(hero.vx) <= drag * dt:
            hero.vx = 0.0
        else:
            hero.vx -= (1.0 if hero.vx > 0 else -1.0) * drag * dt

    # Buffered + coyote jump execution, OR mid-air double jump
    if hero.jump_buffer_timer > 0.0 and hero.coyote_timer > 0.0:
        hero.vy = JUMP_VELOCITY
        hero.on_ground = False
        hero.standing_block_id = None
        hero.jumps_remaining = 1
        hero.coyote_timer = 0.0
        hero.jump_buffer_timer = 0.0
        events.jumped = True
    elif jump_just_pressed and not hero.on_ground and hero.jumps_remaining > 0:
        hero.vy = DOUBLE_JUMP_VELOCITY
        hero.jumps_remaining = 0
        hero.jump_buffer_timer = 0.0
        events.double_jumped = True

    # Variable jump height when player releases jump key early
    if not jump_held and hero.vy < -170.0:
        hero.vy *= 0.82

    # Gravity
    hero.vy = min(MAX_FALL_SPEED, hero.vy + GRAVITY * dt)

    prev_bottom = hero.y + hero.height
    prev_top = hero.y

    # Integrate horizontal & clamp to safe play bounds (never overlap System Tray clock)
    hero.x += hero.vx * dt
    min_x = snapshot.play_left
    max_x = max(min_x, snapshot.play_right - hero.width)
    if hero.x < min_x:
        hero.x = min_x
        hero.vx = 0.0
    elif hero.x > max_x:
        hero.x = max_x
        hero.vx = 0.0

    # Solid horizontal (left/right wall) collision against floating '?' Mystery Boxes
    for box in boxes:
        b_rect = box.rect
        if (hero.y + hero.height) > b_rect.top + 3.0 and hero.y < b_rect.bottom - 3.0:
            if hero.x + hero.width > b_rect.left and hero.x < b_rect.right:
                if hero.vx > 0.0:
                    hero.x = b_rect.left - hero.width
                    hero.vx = 0.0
                elif hero.vx < 0.0:
                    hero.x = b_rect.right
                    hero.vx = 0.0

    # Integrate vertical & keep inside overlay ceiling
    hero.y += hero.vy * dt
    if hero.y < 6.0:
        hero.y = 6.0
        if hero.vy < 0.0:
            hero.vy = 0.0

    # Solid swept head-bump check against floating '?' Mystery Boxes (even at high spring bounce speeds)
    if hero.vy < 0.0:
        h_rect = hero.rect
        for box in boxes:
            b_rect = box.rect
            if (
                h_rect.right > b_rect.left + 2.0
                and h_rect.left < b_rect.right - 2.0
                and prev_top >= b_rect.top
                and h_rect.top <= b_rect.bottom
                and h_rect.bottom > b_rect.top
            ):
                hero.y = b_rect.bottom
                hero.vy = 60.0
                box.bump_timer = 1.0
                if not box.hit:
                    box.hit = True
                    events.hit_boxes.append(box)
                break

    # Landing resolution: solid top of '?' Mystery Boxes, one-way Taskbar app icons, and taskbar ground
    hero.on_ground = False
    hero.standing_block_id = None
    cur_bottom = hero.y + hero.height
    hero_left = hero.x + 2.0
    hero_right = hero.x + hero.width - 2.0

    if hero.vy >= 0.0:
        # 1. Check landing on top of floating mystery boxes (swept so fast falls never tunnel through)
        for box in boxes:
            b_rect = box.rect
            if (
                hero_right > b_rect.left + 2.0
                and hero_left < b_rect.right - 2.0
                and prev_bottom <= b_rect.bottom
                and cur_bottom >= b_rect.top
                and hero.y < b_rect.top
            ):
                hero.y = b_rect.top - hero.height
                hero.vy = 0.0
                hero.on_ground = True
                cur_bottom = hero.y + hero.height
                break

        # 2. Check landing on real Taskbar app icon blocks
        if not hero.on_ground:
            for blk in snapshot.blocks:
                r = blk.rect
                if (
                    hero_right > r.left + 2.0
                    and hero_left < r.right - 2.0
                    and prev_bottom <= r.top + 7.0
                    and cur_bottom >= r.top
                ):
                    hero.y = r.top - hero.height
                    if blk.kind == PlatformKind.RUNNING_SPRING and not was_on_ground:
                        # Running app icons act as bouncy spring pads and refresh mid-air jump!
                        hero.vy = SPRING_BOUNCE_VELOCITY
                        hero.on_ground = False
                        hero.standing_block_id = None
                        hero.jumps_remaining = 1
                        blk.bounce_anim = 1.0
                        events.bounced_block = blk
                    else:
                        hero.vy = 0.0
                        hero.on_ground = True
                        hero.standing_block_id = blk.block_id
                        if not was_on_ground:
                            blk.bounce_anim = 0.55
                    cur_bottom = hero.y + hero.height
                    break

        # 3. Check taskbar floor (ground_y)
        if not hero.on_ground and cur_bottom >= snapshot.ground_y:
            hero.y = snapshot.ground_y - hero.height
            hero.vy = 0.0
            hero.on_ground = True
            hero.standing_block_id = None

    if hero.on_ground and not was_on_ground:
        events.landed = True

    hero.anim_time += dt
    return events

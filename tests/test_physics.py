"""Unit tests for Taskbar Runner 2D platformer physics and collision."""

from __future__ import annotations

from runner.game.physics import (
    BOOST_RUN_SPEED,
    DOUBLE_JUMP_VELOCITY,
    MAX_RUN_SPEED,
    SPRING_BOUNCE_VELOCITY,
    step_hero_physics,
)
from runner.game.world_types import (
    AppBlock,
    HeroState,
    MysteryBox,
    PlatformKind,
    Rect,
    TaskbarSnapshot,
)


def _make_snapshot(blocks=None) -> TaskbarSnapshot:
    return TaskbarSnapshot(
        screen_width=1920,
        screen_height=1080,
        taskbar_rect=Rect(0, 1032, 1920, 1080),
        overlay_height=152,
        play_left=8.0,
        play_right=1740.0,
        ground_y=150.0,
        blocks=blocks or [],
    )


def test_hero_jumps_and_lands_on_taskbar_ground() -> None:
    snap = _make_snapshot()
    hero = HeroState(x=100.0, y=snap.ground_y - 24.0, on_ground=True)

    ev = step_hero_physics(hero, snap, [], dt=0.016, move_dir=1, jump_held=True, jump_just_pressed=True)
    assert ev.jumped is True
    assert hero.vy < 0.0
    assert hero.on_ground is False

    # Simulate until hero returns to taskbar floor
    landed = False
    for _ in range(120):
        step_ev = step_hero_physics(hero, snap, [], dt=0.016, move_dir=1, jump_held=False, jump_just_pressed=False)
        if step_ev.landed:
            landed = True
            break

    assert landed is True
    assert hero.on_ground is True
    assert hero.y + hero.height == snap.ground_y


def test_landing_on_pinned_app_vs_running_spring_app() -> None:
    pinned = AppBlock(
        block_id="Appid:Pinned",
        name="Notepad",
        rect=Rect(400.0, 110.0, 444.0, 146.0),
        kind=PlatformKind.PINNED_BLOCK,
    )
    running = AppBlock(
        block_id="Appid:VSCode",
        name="Visual Studio Code",
        rect=Rect(500.0, 106.0, 544.0, 146.0),
        kind=PlatformKind.RUNNING_SPRING,
        running_windows=1,
    )
    snap = _make_snapshot([pinned, running])

    # Drop onto pinned app -> stands solidly on top
    hero = HeroState(x=410.0, y=80.0, vy=180.0, on_ground=False)
    for _ in range(15):
        step_hero_physics(hero, snap, [], dt=0.016, move_dir=0, jump_held=False, jump_just_pressed=False)
    assert hero.on_ground is True
    assert hero.standing_block_id == "Appid:Pinned"
    assert abs((hero.y + hero.height) - pinned.rect.top) < 0.01

    # Drop onto running app -> triggers spring bounce higher!
    hero2 = HeroState(x=510.0, y=76.0, vy=200.0, on_ground=False)
    bounced_blk = None
    for _ in range(15):
        ev = step_hero_physics(hero2, snap, [], dt=0.016, move_dir=0, jump_held=False, jump_just_pressed=False)
        if ev.bounced_block is not None:
            bounced_blk = ev.bounced_block
            break
    assert bounced_blk is not None
    assert bounced_blk.block_id == "Appid:VSCode"
    assert hero2.vy == SPRING_BOUNCE_VELOCITY
    assert hero2.on_ground is False


def test_head_bump_hits_mystery_box_and_clamps_inside_play_zone() -> None:
    snap = _make_snapshot()
    box = MysteryBox(x=300.0, y=70.0, size=20.0)
    hero = HeroState(x=298.0, y=92.0, vy=-320.0, on_ground=False)

    ev = step_hero_physics(hero, snap, [box], dt=0.016, move_dir=0, jump_held=True, jump_just_pressed=False)
    assert box.hit is True
    assert box in ev.hit_boxes
    assert hero.vy > 0.0

    # Clamp against System Tray right boundary (never overlaps clock)
    hero_edge = HeroState(x=snap.play_right - 10.0, y=snap.ground_y - 24.0, vx=300.0, on_ground=True)
    step_hero_physics(hero_edge, snap, [], dt=0.05, move_dir=1, jump_held=False, jump_just_pressed=False)
    assert hero_edge.x + hero_edge.width <= snap.play_right


def test_mystery_box_is_solid_on_all_four_sides_and_never_tunnels_on_spring_jump() -> None:
    snap = _make_snapshot()
    box = MysteryBox(x=300.0, y=60.0, size=20.0)

    # 1. Side collision from left: hero stops flush against box left wall
    hero_side = HeroState(x=274.0, y=58.0, vx=240.0, vy=0.0, on_ground=False)
    step_hero_physics(hero_side, snap, [box], dt=0.02, move_dir=1, jump_held=False, jump_just_pressed=False)
    assert hero_side.x + hero_side.width <= box.rect.left + 0.01
    assert hero_side.vx == 0.0

    # 2. High-speed spring bounce from underneath: never tunnels through box!
    hero_fast = HeroState(x=298.0, y=88.0, vy=SPRING_BOUNCE_VELOCITY, on_ground=False)
    ev = step_hero_physics(hero_fast, snap, [box], dt=0.03, move_dir=0, jump_held=True, jump_just_pressed=False)
    assert box.hit is True
    assert box in ev.hit_boxes
    assert hero_fast.y >= box.rect.bottom - 6.0  # stopped below box, not teleported above
    assert hero_fast.vy > 0.0


def test_double_jump_and_coffee_speed_boost() -> None:
    snap = _make_snapshot()
    hero = HeroState(x=100.0, y=snap.ground_y - 24.0, on_ground=True)

    # First jump from ground
    ev1 = step_hero_physics(hero, snap, [], dt=0.016, move_dir=0, jump_held=True, jump_just_pressed=True)
    assert ev1.jumped is True
    assert ev1.double_jumped is False
    assert hero.jumps_remaining == 1

    # Advance into mid-air, then trigger double jump once
    step_hero_physics(hero, snap, [], dt=0.05, move_dir=0, jump_held=True, jump_just_pressed=False)
    ev2 = step_hero_physics(hero, snap, [], dt=0.016, move_dir=0, jump_held=True, jump_just_pressed=True)
    assert ev2.double_jumped is True
    assert hero.vy <= DOUBLE_JUMP_VELOCITY + 30.0
    assert hero.jumps_remaining == 0

    # A third mid-air press must NOT trigger another jump
    ev3 = step_hero_physics(hero, snap, [], dt=0.016, move_dir=0, jump_held=True, jump_just_pressed=True)
    assert ev3.double_jumped is False

    # Coffee speed boost allows running faster than MAX_RUN_SPEED
    hero_boost = HeroState(x=100.0, y=snap.ground_y - 24.0, on_ground=True, speed_boost_timer=5.0)
    for _ in range(30):
        step_hero_physics(hero_boost, snap, [], dt=0.02, move_dir=1, jump_held=False, jump_just_pressed=False)
    assert hero_boost.vx > MAX_RUN_SPEED
    assert hero_boost.vx <= BOOST_RUN_SPEED + 0.01

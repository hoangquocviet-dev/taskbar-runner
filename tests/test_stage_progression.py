"""Unit tests verifying coin-clear Finish Flag progression, 3 Hearts, Shield, and Game Over restart."""

from __future__ import annotations

from runner.config import AppConfig
from runner.game.engine import MAX_HEARTS, TaskbarGameEngine
from runner.game.world_types import EnemyEntity, GameMode, Rect, TaskbarSnapshot


def _snap() -> TaskbarSnapshot:
    return TaskbarSnapshot(1920, 1080, Rect(0, 1032, 1920, 1080), 152, 8.0, 1740.0, 150.0, [])


def test_stage_raises_finish_flag_after_all_coins_and_advances_when_flag_touched() -> None:
    snap = _snap()
    eng = TaskbarGameEngine(AppConfig(), snap, on_high_score=lambda _: None)
    eng.set_mode(GameMode.PLAY)

    assert eng.stage == 1
    assert eng.finish_flag is None
    initial_total = eng.stage_coins_total
    assert initial_total >= 5

    # Simulate 20 seconds without collecting all coins -> stays on Stage 1 with no Finish Flag
    for _ in range(1200):
        eng.update(snap, dt=1.0 / 60.0, move_dir=0, jump_held=False)
    assert eng.stage == 1
    assert eng.finish_flag is None
    assert eng.remaining_stage_coins() == initial_total

    # Collect all stage coins except the last one -> still no Finish Flag
    stage_coins = [c for c in eng.coins if c.is_stage_coin]
    for coin in stage_coins[:-1]:
        coin.collected = True
        eng.stage_coins_collected += 1
    eng.update(snap, dt=0.016)
    assert eng.stage == 1
    assert eng.finish_flag is None

    # Collect the final stage coin -> Finish Flag pops up, STILL Stage 1 until hero reaches the flag!
    last_coin = [c for c in eng.coins if c.is_stage_coin][0]
    eng.hero.x = last_coin.x - eng.hero.width * 0.5
    eng.hero.y = last_coin.y - eng.hero.height * 0.5
    eng.update(snap, dt=0.016)
    assert eng.remaining_stage_coins() == 0
    assert eng.finish_flag is not None
    assert eng.finish_flag.reached is False
    assert eng.stage == 1

    # Touch the Finish Flag -> Stage 1 Clear bonus, then advances to Stage 2
    eng.hero.x = eng.finish_flag.x - eng.hero.width * 0.5
    eng.hero.y = snap.ground_y - eng.hero.height
    eng.update(snap, dt=0.016)
    assert eng.finish_flag.reached is True
    assert eng.score >= 50

    for _ in range(100):
        eng.update(snap, dt=0.02)
    assert eng.stage == 2
    assert eng.finish_flag is None
    assert eng.stage_coins_total > initial_total
    assert eng.remaining_stage_coins() == eng.stage_coins_total


def test_hearts_shield_absorb_game_over_and_space_restart() -> None:
    snap = _snap()
    eng = TaskbarGameEngine(AppConfig(), snap, on_high_score=lambda _: None)
    eng.set_mode(GameMode.PLAY)
    assert eng.hearts == MAX_HEARTS

    # Position hero safely on ground with an enemy walking straight into them from the side
    def _force_side_hit() -> None:
        eng.hero.invuln_timer = 0.0
        eng.hero.x = 500.0
        eng.hero.y = snap.ground_y - eng.hero.height
        eng.hero.vy = 0.0
        eng.enemies = [EnemyEntity(x=512.0, y=snap.ground_y - 18.0, vx=-50.0, kind="bug")]
        eng.update(snap, dt=0.016)

    # Shield absorbs 1 full hit without losing a heart
    eng.hero.shield_active = True
    _force_side_hit()
    assert eng.hero.shield_active is False
    assert eng.hearts == MAX_HEARTS

    # Next 3 hits deplete hearts to 0 and trigger Game Over
    _force_side_hit()
    assert eng.hearts == 2
    assert eng.game_over is False
    _force_side_hit()
    assert eng.hearts == 1
    assert eng.game_over is False
    _force_side_hit()
    assert eng.hearts == 0
    assert eng.game_over is True

    # Space press restarts cleanly at Stage 1 with full 3 hearts
    eng.notify_jump_pressed()
    eng.update(snap, dt=0.016)
    assert eng.game_over is False
    assert eng.hearts == MAX_HEARTS
    assert eng.stage == 1
    assert eng.score == 0

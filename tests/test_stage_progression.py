"""Unit tests verifying structured coin-clear Stage 1 -> Stage 2 progression."""

from __future__ import annotations

from runner.config import AppConfig
from runner.game.engine import TaskbarGameEngine
from runner.game.world_types import GameMode, Rect, TaskbarSnapshot


def _snap() -> TaskbarSnapshot:
    return TaskbarSnapshot(1920, 1080, Rect(0, 1032, 1920, 1080), 152, 8.0, 1740.0, 150.0, [])


def test_stage_does_not_auto_advance_until_all_stage_coins_are_collected() -> None:
    snap = _snap()
    eng = TaskbarGameEngine(AppConfig(), snap, on_high_score=lambda _: None)
    eng.set_mode(GameMode.PLAY)

    assert eng.stage == 1
    initial_total = eng.stage_coins_total
    assert initial_total >= 5

    # Simulate 20 seconds without collecting all coins -> must STAY on Stage 1, no random extra coins spawned!
    for _ in range(1200):
        eng.update(snap, dt=1.0 / 60.0, move_dir=0, jump_held=False)
    assert eng.stage == 1
    assert eng.remaining_stage_coins() == initial_total

    # Collect all stage coins except the last one -> still Stage 1
    stage_coins = [c for c in eng.coins if c.is_stage_coin]
    for coin in stage_coins[:-1]:
        coin.collected = True
        eng.stage_coins_collected += 1
    eng.update(snap, dt=0.016)
    assert eng.stage == 1
    assert eng.remaining_stage_coins() == 1

    # Collect the final stage coin -> triggers STAGE 1 CLEAR, then advances to Stage 2 after brief celebration
    last_coin = [c for c in eng.coins if c.is_stage_coin][0]
    eng.hero.x = last_coin.x - eng.hero.width * 0.5
    eng.hero.y = last_coin.y - eng.hero.height * 0.5
    eng.update(snap, dt=0.016)
    assert eng.remaining_stage_coins() == 0
    assert eng.score >= 50  # includes Stage 1 clear bonus

    for _ in range(100):
        eng.update(snap, dt=0.02)
    assert eng.stage == 2
    assert eng.stage_coins_total > initial_total
    assert eng.remaining_stage_coins() == eng.stage_coins_total

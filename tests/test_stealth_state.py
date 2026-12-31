"""Unit tests for Work-Safe keyboard hook state machine, Boss Key 0ms hide, and Engine modes."""

from __future__ import annotations

from pathlib import Path

from runner.config import AppConfig
from runner.game.engine import TaskbarGameEngine
from runner.game.world_types import GameMode, HeroCharacter, Rect, TaskbarSnapshot
from runner.system.input_controller import (
    StealthInputState,
    VK_A,
    VK_CONTROL,
    VK_D,
    VK_ESCAPE,
    VK_G,
    VK_MENU,
    VK_SHIFT,
    VK_SPACE,
)


def test_chill_mode_never_swallows_normal_work_keys() -> None:
    st = StealthInputState(initial_mode=GameMode.CHILL)
    # Normal typing and Esc pass straight through in CHILL mode
    assert st.handle_key(VK_A, True).swallow is False
    assert st.handle_key(VK_SPACE, True).swallow is False
    assert st.handle_key(VK_ESCAPE, True).swallow is False
    assert st.get_mode() == GameMode.CHILL


def test_alt_g_toggles_play_and_esc_triggers_boss_hide() -> None:
    st = StealthInputState(initial_mode=GameMode.CHILL)

    # Press Alt+G -> enters PLAY
    st.handle_key(VK_MENU, True)
    dec = st.handle_key(VK_G, True)
    st.handle_key(VK_G, False)
    st.handle_key(VK_MENU, False)
    assert dec.swallow is True
    assert dec.new_mode == GameMode.PLAY
    assert st.get_mode() == GameMode.PLAY

    # Movement keys swallowed while playing
    dec_right = st.handle_key(VK_D, True)
    assert dec_right.swallow is True
    assert st.get_move_input() == (1, False)

    dec_jump = st.handle_key(VK_SPACE, True)
    assert dec_jump.swallow is True
    assert dec_jump.jump_pressed is True
    assert st.get_move_input() == (1, True)

    # Esc in PLAY -> instant 0ms Boss Key hide & clears held keys
    dec_boss = st.handle_key(VK_ESCAPE, True)
    assert dec_boss.swallow is True
    assert dec_boss.new_mode == GameMode.BOSS_HIDDEN
    assert st.get_mode() == GameMode.BOSS_HIDDEN
    assert st.get_move_input() == (0, False)


def test_ctrl_shift_space_boss_key_works_from_any_mode_and_work_typing_auto_pauses() -> None:
    st = StealthInputState(initial_mode=GameMode.PLAY, auto_chill_on_work=True)

    # Typing a non-game key (e.g. 'E' = 0x45) auto-releases to CHILL without swallowing the key
    dec_work = st.handle_key(0x45, True)
    assert dec_work.swallow is False
    assert dec_work.new_mode == GameMode.CHILL
    assert st.get_mode() == GameMode.CHILL

    # Global Boss Key Ctrl+Shift+Space works even from CHILL
    st.handle_key(VK_CONTROL, True)
    st.handle_key(VK_SHIFT, True)
    dec_boss = st.handle_key(VK_SPACE, True)
    assert dec_boss.swallow is True
    assert dec_boss.new_mode == GameMode.BOSS_HIDDEN
    assert st.get_mode() == GameMode.BOSS_HIDDEN


def test_alt_g_key_repeat_does_not_flip_mode_back_immediately() -> None:
    st = StealthInputState(initial_mode=GameMode.CHILL)
    st.sync_live_modifiers(ctrl=False, shift=False, alt=True)
    # First Alt+G switches CHILL -> PLAY
    d1 = st.handle_key(VK_G, True)
    assert d1.new_mode == GameMode.PLAY
    # Key-repeat while still holding Alt+G must NOT flip back to CHILL
    d2 = st.handle_key(VK_G, True)
    assert d2.swallow is True
    assert d2.new_mode is None
    assert st.get_mode() == GameMode.PLAY
    # Releasing G resets latch
    st.handle_key(VK_G, False)
    st.sync_live_modifiers(ctrl=False, shift=False, alt=False)
    assert st.get_mode() == GameMode.PLAY


def test_engine_config_persistence_and_boss_hidden_freezes_simulation(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.json"
    cfg = AppConfig(character=HeroCharacter.PIXEL_CAT.value, high_score=0, sound_enabled=False)
    cfg.save(cfg_path)
    loaded = AppConfig.load(cfg_path)
    assert loaded.sound_enabled is False
    assert loaded.character == HeroCharacter.PIXEL_CAT.value

    snap = TaskbarSnapshot(1920, 1080, Rect(0, 1032, 1920, 1080), 152, 8.0, 1740.0, 150.0, [])
    engine = TaskbarGameEngine(loaded, snap, on_high_score=lambda _: None)
    engine.set_mode(GameMode.PLAY)
    assert len(engine.coins) > 0

    engine.set_mode(GameMode.BOSS_HIDDEN)
    x_before = engine.hero.x
    engine.update(snap, dt=0.016, move_dir=1, jump_held=True)
    assert engine.hero.x == x_before

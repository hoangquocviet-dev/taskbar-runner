"""Unit tests for dynamic Windows Taskbar layout sync & Win11/Win10 button classification."""

from __future__ import annotations

from runner.game.level_sync import LevelSynchronizer
from runner.game.world_types import HeroState, PlatformKind, RawTaskbarButton, Rect
from runner.system.taskbar_scanner import (
    build_snapshot_from_buttons,
    has_unread_signal,
    parse_running_count,
)


def test_parse_running_count_and_unread_signal_localized() -> None:
    assert parse_running_count("Google Chrome - 2 running windows") == 2
    assert parse_running_count("Visual Studio Code - 1 cửa sổ đang chạy") == 1
    assert parse_running_count("File Explorer") == 0

    assert has_unread_signal("(3) Zalo") is True
    assert has_unread_signal("Microsoft Teams - 2 unread messages") is True
    assert has_unread_signal("Google Chrome") is False


def test_build_snapshot_classifies_win11_centered_buttons_and_protects_tray() -> None:
    tb = Rect(0.0, 1032.0, 1920.0, 1080.0)
    raw = [
        RawTaskbarButton("StartButton", "Start", Rect(620, 1036, 660, 1076), is_system=True),
        RawTaskbarButton("Appid:Chrome", "Google Chrome", Rect(670, 1036, 714, 1076), running_windows=0),
        RawTaskbarButton("Appid:VSCode", "VS Code", Rect(720, 1036, 764, 1076), running_windows=2),
        RawTaskbarButton("Appid:Terminal", "Windows Terminal", Rect(770, 1036, 814, 1076), running_windows=1, is_active=True),
        RawTaskbarButton("Appid:Zalo", "(5) Zalo", Rect(820, 1036, 864, 1076), running_windows=1, has_alert=True),
    ]
    snap = build_snapshot_from_buttons(1920, 1080, tb, overlay_height=152, raw_buttons=raw, tray_left=1720.0)

    assert snap.play_right == 1712.0
    kinds = {b.block_id: b.kind for b in snap.blocks}
    assert kinds["StartButton"] == PlatformKind.SYSTEM_PAD
    assert kinds["Appid:Chrome"] == PlatformKind.PINNED_BLOCK
    assert kinds["Appid:VSCode"] == PlatformKind.RUNNING_SPRING
    assert kinds["Appid:Terminal"] == PlatformKind.ACTIVE_HOME
    assert kinds["Appid:Zalo"] == PlatformKind.ALERT_PING


def test_level_sync_carries_hero_on_win11_center_shift_and_drops_when_app_closes() -> None:
    tb = Rect(0.0, 1032.0, 1920.0, 1080.0)
    syncer = LevelSynchronizer()

    # Frame 1: Chrome at x=700, hero standing on Chrome
    snap1 = build_snapshot_from_buttons(
        1920, 1080, tb, 152,
        [RawTaskbarButton("Appid:Chrome", "Chrome", Rect(700, 1036, 744, 1076))],
        tray_left=1720.0,
    )
    hero = HeroState(x=710.0, y=snap1.blocks[0].rect.top - 24.0, on_ground=True, standing_block_id="Appid:Chrome")
    syncer.sync(snap1, hero)

    # Frame 2: New app opened -> Win11 centered taskbar shifts Chrome left by 22px, and Zalo fires alert
    snap2 = build_snapshot_from_buttons(
        1920, 1080, tb, 152,
        [
            RawTaskbarButton("Appid:Chrome", "Chrome", Rect(678, 1036, 722, 1076)),
            RawTaskbarButton("Appid:Zalo", "(1) Zalo", Rect(728, 1036, 772, 1076), running_windows=1, has_alert=True),
        ],
        tray_left=1720.0,
    )
    _, alerted = syncer.sync(snap2, hero)
    assert abs(hero.x - 688.0) < 0.01  # Hero carried smoothly by -22px!
    assert len(alerted) == 1
    assert alerted[0].block_id == "Appid:Zalo"

    # Frame 3: Chrome closed -> hero detaches cleanly and falls under gravity
    snap3 = build_snapshot_from_buttons(
        1920, 1080, tb, 152,
        [RawTaskbarButton("Appid:Zalo", "(1) Zalo", Rect(700, 1036, 744, 1076), running_windows=1, has_alert=True)],
        tray_left=1720.0,
    )
    _, alerted3 = syncer.sync(snap3, hero)
    assert hero.standing_block_id is None
    assert hero.on_ground is False
    assert alerted3 == []  # Already alerted previously, no duplicate spam

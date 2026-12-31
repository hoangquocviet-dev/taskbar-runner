"""Dynamic level synchronization between live Windows Taskbar icons and game terrain."""

from __future__ import annotations

from typing import Dict, List, Tuple

from runner.game.world_types import AppBlock, HeroState, PlatformKind, TaskbarSnapshot


class LevelSynchronizer:
    """Reconciles real-time taskbar changes (app open/close/center-shift) with hero physics."""

    def __init__(self) -> None:
        self._prev_blocks: Dict[str, AppBlock] = {}
        self._prev_alert_ids: set[str] = set()

    def sync(self, snapshot: TaskbarSnapshot, hero: HeroState) -> Tuple[TaskbarSnapshot, List[AppBlock]]:
        """Update block deltas/animations, carry hero with shifted icons, and return newly alerted blocks."""
        newly_alerted: List[AppBlock] = []
        current_by_id: Dict[str, AppBlock] = {}

        for blk in snapshot.blocks:
            prev = self._prev_blocks.get(blk.block_id)
            if prev is not None:
                blk.delta_x = blk.rect.left - prev.rect.left
                blk.bounce_anim = prev.bounce_anim
            else:
                blk.delta_x = 0.0
            if blk.kind == PlatformKind.ALERT_PING and blk.block_id not in self._prev_alert_ids:
                newly_alerted.append(blk)
            current_by_id[blk.block_id] = blk

        # Keep hero synced if standing on a real taskbar icon that shifted (e.g. Win11 centered taskbar)
        if hero.standing_block_id is not None:
            stood = current_by_id.get(hero.standing_block_id)
            if stood is None:
                # App was closed while hero stood on it -> gently drop toward taskbar floor
                hero.standing_block_id = None
                hero.on_ground = False
            else:
                if abs(stood.delta_x) > 0.01 and abs(stood.delta_x) < 240.0:
                    hero.x += stood.delta_x
                # Snap cleanly to block top if elevation changed (e.g. pinned -> running)
                hero.y = stood.rect.top - hero.height

        # Clamp hero inside safe play zone (never overlapping System Tray clock)
        max_x = max(snapshot.play_left, snapshot.play_right - hero.width)
        hero.x = max(snapshot.play_left, min(max_x, hero.x))
        if hero.y + hero.height > snapshot.ground_y:
            hero.y = snapshot.ground_y - hero.height
            hero.vy = 0.0
            hero.on_ground = True

        self._prev_blocks = current_by_id
        self._prev_alert_ids = {b.block_id for b in snapshot.blocks if b.kind == PlatformKind.ALERT_PING}
        return snapshot, newly_alerted

"""Core data types for Taskbar Runner."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


@dataclass(frozen=True)
class Rect:
    """Axis-aligned rectangle in logical screen or overlay coordinates."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return max(0.0, self.right - self.left)

    @property
    def height(self) -> float:
        return max(0.0, self.bottom - self.top)

    @property
    def cx(self) -> float:
        return (self.left + self.right) * 0.5

    @property
    def cy(self) -> float:
        return (self.top + self.bottom) * 0.5

    def intersects(self, other: "Rect") -> bool:
        return (
            self.left < other.right
            and self.right > other.left
            and self.top < other.bottom
            and self.bottom > other.top
        )

    def shifted(self, dx: float = 0.0, dy: float = 0.0) -> "Rect":
        return Rect(self.left + dx, self.top + dy, self.right + dx, self.bottom + dy)


class PlatformKind(str, Enum):
    """Gameplay role assigned to each real Windows Taskbar icon."""

    SYSTEM_PAD = "system_pad"        # Start / Search / Widgets low step
    PINNED_BLOCK = "pinned_block"    # Pinned app (not currently running) -> solid block
    RUNNING_SPRING = "running_spring"  # Running app -> bouncy spring platform
    ACTIVE_HOME = "active_home"      # Currently focused app -> glowing home / checkpoint
    ALERT_PING = "alert_ping"        # App with unread badge/notification -> spawns bonus/boss


class GameMode(str, Enum):
    """Top-level stealth and play modes."""

    CHILL = "chill"            # Idle decorative mode: hero strolls/naps, zero key capture
    PLAY = "play"              # Active gameplay mode: arrow/WASD/Space controlled
    BOSS_HIDDEN = "boss_hidden"  # 0ms instant stealth hide


class HeroCharacter(str, Enum):
    """Original pixel-art selectable heroes (100% clean-room)."""

    PIXEL_CAT = "pixel_cat"
    PIXEL_DEV = "pixel_dev"


@dataclass
class RawTaskbarButton:
    """Raw button metadata extracted from Shell_TrayWnd (physical/logical already scaled)."""

    button_id: str
    name: str
    rect: Rect
    is_system: bool = False
    running_windows: int = 0
    is_active: bool = False
    has_alert: bool = False


@dataclass
class AppBlock:
    """Physical platform in overlay-local coordinates bound to a real Taskbar icon."""

    block_id: str
    name: str
    rect: Rect
    kind: PlatformKind
    running_windows: int = 0
    is_active: bool = False
    has_alert: bool = False
    delta_x: float = 0.0
    bounce_anim: float = 0.0  # 0..1 compression/bounce feedback timer


@dataclass
class TaskbarSnapshot:
    """Live geometry of the primary screen's Taskbar and its interactive app blocks."""

    screen_width: int
    screen_height: int
    taskbar_rect: Rect
    overlay_height: int
    play_left: float
    play_right: float
    ground_y: float  # Y coordinate of taskbar floor in overlay-local coordinates
    blocks: List[AppBlock] = field(default_factory=list)
    taskbar_hidden: bool = False
    timestamp: float = 0.0


@dataclass
class HeroState:
    """Kinematic and animation state of the player hero."""

    x: float = 80.0
    y: float = 110.0
    vx: float = 0.0
    vy: float = 0.0
    width: float = 24.0
    height: float = 24.0
    facing: int = 1  # 1 = right, -1 = left
    on_ground: bool = True
    standing_block_id: Optional[str] = None
    jumps_remaining: int = 2  # Ground jump + 1 mid-air double jump
    coyote_timer: float = 0.0
    jump_buffer_timer: float = 0.0
    invuln_timer: float = 0.0
    speed_boost_timer: float = 0.0
    shield_active: bool = False
    anim_time: float = 0.0
    chill_state: str = "walk"  # "walk", "sit", "nap"
    chill_timer: float = 3.0
    chill_dir: int = 1

    @property
    def rect(self) -> Rect:
        return Rect(self.x, self.y, self.x + self.width, self.y + self.height)


@dataclass
class CoinEntity:
    """Collectible coin / coffee cup floating above the taskbar."""

    x: float
    y: float
    radius: float = 7.0
    value: int = 10
    bob_phase: float = 0.0
    kind: str = "coin"  # "coin", "coffee", "heart", "shield"
    is_stage_coin: bool = True  # Must collect all stage coins to advance to next stage
    collected: bool = False

    @property
    def rect(self) -> Rect:
        return Rect(self.x - self.radius, self.y - self.radius, self.x + self.radius, self.y + self.radius)


@dataclass
class FinishFlag:
    """Goal flag raised on the opposite end of the taskbar once all stage coins are collected."""

    x: float
    ground_y: float
    height: float = 54.0
    reached: bool = False
    raise_anim: float = 0.0

    @property
    def rect(self) -> Rect:
        return Rect(self.x - 10.0, self.ground_y - self.height, self.x + 14.0, self.ground_y)


@dataclass
class MysteryBox:
    """Hittable '?' bonus block floating above an app icon."""

    x: float
    y: float
    size: float = 20.0
    hit: bool = False
    bump_timer: float = 0.0
    source_block_id: str = ""

    @property
    def rect(self) -> Rect:
        offset = -5.0 * self.bump_timer if self.bump_timer > 0 else 0.0
        return Rect(self.x, self.y + offset, self.x + self.size, self.y + self.size + offset)


@dataclass
class EnemyEntity:
    """Patrolling pixel obstacle (Bug or Deadline ping) that can be stomped."""

    x: float
    y: float
    vx: float
    width: float = 20.0
    height: float = 18.0
    kind: str = "bug"  # "bug" or "deadline"
    alive: bool = True
    squish_timer: float = 0.0
    anim_time: float = 0.0

    @property
    def rect(self) -> Rect:
        return Rect(self.x, self.y, self.x + self.width, self.y + self.height)


@dataclass
class Particle:
    """Tiny pixel burst particle for stomps, bounces, and pickups."""

    x: float
    y: float
    vx: float
    vy: float
    color: str
    size: float = 3.0
    life: float = 0.45
    max_life: float = 0.45


@dataclass
class FloatingText:
    """Short floating score popup (+10, BOUNCE!, BUG FIXED!)."""

    x: float
    y: float
    text: str
    color: str = "#FFE066"
    life: float = 0.8
    max_life: float = 0.8

"""Persistent user configuration for Taskbar Runner."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from runner.game.world_types import HeroCharacter


def get_config_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        base = Path(appdata) / "TaskbarRunner"
    else:
        base = Path.home() / ".taskbar_runner"
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_config_path() -> Path:
    return get_config_dir() / "config.json"


@dataclass
class AppConfig:
    character: str = HeroCharacter.PIXEL_CAT.value
    high_score: int = 0
    sound_enabled: bool = False  # Always muted by default for office stealth
    stealth_hud: bool = False
    auto_hide_fullscreen: bool = True
    auto_chill_on_work: bool = True
    overlay_height: int = 152

    @classmethod
    def load(cls, path: Path | None = None) -> "AppConfig":
        cfg_path = path or get_config_path()
        if not cfg_path.exists():
            return cls()
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return cls()
            char = str(raw.get("character", cls.character))
            valid_chars = {c.value for c in HeroCharacter}
            if char not in valid_chars:
                char = cls.character
            return cls(
                character=char,
                high_score=max(0, int(raw.get("high_score", 0))),
                sound_enabled=bool(raw.get("sound_enabled", False)),
                stealth_hud=bool(raw.get("stealth_hud", False)),
                auto_hide_fullscreen=bool(raw.get("auto_hide_fullscreen", True)),
                auto_chill_on_work=bool(raw.get("auto_chill_on_work", True)),
                overlay_height=max(120, min(220, int(raw.get("overlay_height", 152)))),
            )
        except Exception:
            return cls()

    def save(self, path: Path | None = None) -> None:
        cfg_path = path or get_config_path()
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cfg_path.with_suffix(".json.tmp")
        try:
            tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, cfg_path)
        except Exception:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass

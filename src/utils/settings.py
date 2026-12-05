"""
RhythiaFinder - Persistent Application Settings
Stores user preferences, paths, download queue policies, and playback state cleanly in JSON.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Dict, Any, Optional
from src.utils.paths import get_cache_dir


@dataclass
class AppSettings:
    maps_directory: str = ""
    language: str = "en"
    max_concurrent_downloads: int = 3
    duplicate_policy: str = "rename"       # "rename", "overwrite", "skip"
    auto_install: bool = True
    volume: int = 70
    shuffle: bool = False
    repeat: bool = False
    view_mode: str = "cards"               # "cards", "table"
    sort_by: str = "date"
    sort_desc: bool = True
    last_scan_timestamp: float = 0.0
    enabled_sources: Dict[str, bool] = field(default_factory=lambda: {
        "rhythia_com": True,
        "rhythia_ranked": True,
        "rhythia_popular": True,
    })

    @classmethod
    def default_file(cls) -> Path:
        return get_cache_dir() / "settings.json"

    @classmethod
    def load(cls, path: Optional[Path] = None) -> AppSettings:
        target = path or cls.default_file()
        if target.exists():
            try:
                with open(target, "r", encoding="utf-8") as f:
                    raw: Dict[str, Any] = json.load(f)
                inst = cls()
                for k, v in raw.items():
                    if hasattr(inst, k):
                        setattr(inst, k, v)
                return inst
            except Exception:
                pass
        return cls()

    def save(self, path: Optional[Path] = None) -> None:
        target = path or self.default_file()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, indent=2)
        except Exception:
            pass

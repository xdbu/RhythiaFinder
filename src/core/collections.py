"""
RhythiaFinder - Collections & Favorites Manager
Manages user collections, playlists, and favorites independently from index data.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set
from src.utils.paths import get_cache_dir


@dataclass
class BeatmapCollection:
    name: str
    description: str = ""
    color: str = "#8B9EFF"
    map_ids: Set[str] = field(default_factory=set)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "color": self.color,
            "map_ids": list(self.map_ids),
        }

    @classmethod
    def from_dict(cls, data: dict) -> BeatmapCollection:
        return cls(
            name=data.get("name", "Unnamed"),
            description=data.get("description", ""),
            color=data.get("color", "#8B9EFF"),
            map_ids=set(data.get("map_ids", [])),
        )


class CollectionsManager:
    """
    Persists and manages user collections (Favorites, Practice, Quantum, etc.).
    """

    DEFAULT_COLLECTIONS = [
        ("Favorites", "Your starred and most played beatmaps", "#E17D87"),
        ("Practice", "Challenging patterns for skill development", "#8B9EFF"),
        ("Quantum", "Continuous-coordinate quantum grid maps", "#70B9C8"),
        ("Speed Training", "High BPM streams and fast-paced aim maps", "#E3A66B"),
    ]

    def __init__(self, storage_path: Optional[str] = None):
        if storage_path is None:
            self.file_path = get_cache_dir() / "collections.json"
        else:
            self.file_path = Path(storage_path)

        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._collections: Dict[str, BeatmapCollection] = {}
        self._load()

    def _load(self):
        if self.file_path.exists():
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for c_data in data.get("collections", []):
                        col = BeatmapCollection.from_dict(c_data)
                        self._collections[col.name] = col
            except Exception:
                pass

        # Seed defaults if missing
        for name, desc, color in self.DEFAULT_COLLECTIONS:
            if name not in self._collections:
                self._collections[name] = BeatmapCollection(name=name, description=desc, color=color)

        self.save()

    def save(self):
        try:
            data = {"collections": [c.to_dict() for c in self._collections.values()]}
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def get_collections(self) -> List[BeatmapCollection]:
        return list(self._collections.values())

    def get_collection(self, name: str) -> Optional[BeatmapCollection]:
        return self._collections.get(name)

    def create_collection(self, name: str, description: str = "", color: str = "#8B9EFF") -> bool:
        if name in self._collections:
            return False
        self._collections[name] = BeatmapCollection(name=name, description=description, color=color)
        self.save()
        return True

    def delete_collection(self, name: str) -> bool:
        if name in self._collections:
            del self._collections[name]
            self.save()
            return True
        return False

    def add_to_collection(self, collection_name: str, map_id: str) -> bool:
        col = self._collections.get(collection_name)
        if col:
            col.map_ids.add(map_id)
            self.save()
            return True
        return False

    def remove_from_collection(self, collection_name: str, map_id: str) -> bool:
        col = self._collections.get(collection_name)
        if col and map_id in col.map_ids:
            col.map_ids.remove(map_id)
            self.save()
            return True
        return False

    def is_favorite(self, map_id: str) -> bool:
        fav = self._collections.get("Favorites")
        return bool(fav and map_id in fav.map_ids)

    def toggle_favorite(self, map_id: str) -> bool:
        fav = self._collections.get("Favorites")
        if not fav:
            fav = BeatmapCollection(name="Favorites", color="#E17D87")
            self._collections["Favorites"] = fav

        if map_id in fav.map_ids:
            fav.map_ids.remove(map_id)
            is_fav = False
        else:
            fav.map_ids.add(map_id)
            is_fav = True

        self.save()
        return is_fav

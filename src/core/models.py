"""
RhythiaFinder - Data Models
Defines core data structures for beatmaps, filters, and cleaner reports.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from pathlib import Path
from typing import List, Optional, Dict, Any, Set


class DifficultyTier(IntEnum):
    """
    Rhythia and Sound Space difficulty classifications.
    Matching native SSPM specifications.
    """
    UNRATED = 0
    EASY = 1
    MEDIUM = 2
    HARD = 3
    LOGIC = 4
    TASUKETE = 5

    @classmethod
    def from_value(cls, val: Any) -> DifficultyTier:
        if isinstance(val, DifficultyTier):
            return val
        if hasattr(val, "value"):
            val = val.value
        elif hasattr(val, "name"):
            val = val.name
        if isinstance(val, int):
            if val in cls._value2member_map_:
                return cls(val)
            return cls.UNRATED
        if isinstance(val, str):
            clean = val.strip().lower()
            mapping = {
                "na": cls.UNRATED,
                "unrated": cls.UNRATED,
                "none": cls.UNRATED,
                "0": cls.UNRATED,
                "easy": cls.EASY,
                "1": cls.EASY,
                "medium": cls.MEDIUM,
                "normal": cls.MEDIUM,
                "2": cls.MEDIUM,
                "hard": cls.HARD,
                "3": cls.HARD,
                "logic": cls.LOGIC,
                "expert": cls.LOGIC,
                "insane": cls.LOGIC,
                "4": cls.LOGIC,
                "tasukete": cls.TASUKETE,
                "brrrrr": cls.TASUKETE,
                "master": cls.TASUKETE,
                "extreme": cls.TASUKETE,
                "5": cls.TASUKETE,
            }
            return mapping.get(clean, cls.UNRATED)
        return cls.UNRATED

    @property
    def display_name(self) -> str:
        names = {
            DifficultyTier.UNRATED: "Unrated",
            DifficultyTier.EASY: "Easy",
            DifficultyTier.MEDIUM: "Medium",
            DifficultyTier.HARD: "Hard",
            DifficultyTier.LOGIC: "Logic",
            DifficultyTier.TASUKETE: "Tasukete",
        }
        return names.get(self, "Unrated")

    @property
    def badge_color(self) -> str:
        """Hex color tokens adhering to Anti-Slop & High contrast rules."""
        colors = {
            DifficultyTier.UNRATED: "#64748b",  # Slate
            DifficultyTier.EASY: "#10b981",     # Emerald green
            DifficultyTier.MEDIUM: "#f59e0b",   # Amber
            DifficultyTier.HARD: "#f97316",     # Vibrant Orange
            DifficultyTier.LOGIC: "#ec4899",    # Neon Pink / Magenta
            DifficultyTier.TASUKETE: "#a855f7", # Electric Purple
        }
        return colors.get(self, "#64748b")


class MapFormat(Enum):
    SSPM_V1 = "sspm_v1"
    SSPM_V2 = "sspm_v2"
    ZIP_ARCHIVE = "zip"
    DIRECTORY = "folder"
    UNKNOWN = "unknown"

    @property
    def label(self) -> str:
        labels = {
            MapFormat.SSPM_V1: "SSPM v1",
            MapFormat.SSPM_V2: "SSPM v2",
            MapFormat.ZIP_ARCHIVE: "ZIP Archive",
            MapFormat.DIRECTORY: "Map Folder",
            MapFormat.UNKNOWN: "Unknown",
        }
        return labels.get(self, "Unknown")


@dataclass
class MapMetadata:
    """
    Complete metadata container for an indexed Rhythia beatmap.
    """
    id: str
    file_path: str
    file_name: str
    file_size: int
    mtime: float
    
    # Musical & Chart metadata
    title: str = "Unknown Title"
    artist: str = "Unknown Artist"
    mapper: str = "Unknown Mapper"
    difficulty: DifficultyTier = DifficultyTier.UNRATED
    difficulty_name: str = "Unrated"
    difficulty_rating: float = 0.0
    bpm: float = 0.0
    duration_ms: int = 0
    note_count: int = 0
    is_quantum: bool = False
    
    # Assets
    has_audio: bool = False
    has_cover: bool = False
    audio_ext: str = ""
    audio_path: Optional[str] = None
    cover_path: Optional[str] = None
    
    # Technical
    format: MapFormat = MapFormat.UNKNOWN
    format_version: int = 0
    file_hash: str = ""       # SHA-256 of file for exact byte duplicate check
    content_hash: str = ""    # Note hash or map_id for semantic duplicate check
    
    # State flags
    is_corrupt: bool = False
    error_message: str = ""
    is_duplicate: bool = False
    duplicate_group_id: Optional[str] = None
    
    # Custom tags & notes data
    ai_generated: bool = False
    tags: List[str] = field(default_factory=list)

    @property
    def formatted_duration(self) -> str:
        if self.duration_ms <= 0:
            return "--:--"
        total_seconds = int(self.duration_ms / 1000)
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        return f"{minutes:02d}:{seconds:02d}"

    @property
    def formatted_size(self) -> str:
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"

    @property
    def display_bpm(self) -> str:
        if self.bpm > 0:
            return f"{round(self.bpm)}"
        return "--"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "file_path": self.file_path,
            "file_name": self.file_name,
            "file_size": self.file_size,
            "mtime": self.mtime,
            "title": self.title,
            "artist": self.artist,
            "mapper": self.mapper,
            "difficulty": int(self.difficulty),
            "difficulty_name": self.difficulty_name,
            "difficulty_rating": self.difficulty_rating,
            "bpm": self.bpm,
            "duration_ms": self.duration_ms,
            "note_count": self.note_count,
            "is_quantum": self.is_quantum,
            "has_audio": self.has_audio,
            "has_cover": self.has_cover,
            "audio_ext": self.audio_ext,
            "format": self.format.value,
            "format_version": self.format_version,
            "file_hash": self.file_hash,
            "content_hash": self.content_hash,
            "is_corrupt": self.is_corrupt,
            "error_message": self.error_message,
            "is_duplicate": self.is_duplicate,
            "duplicate_group_id": self.duplicate_group_id,
            "ai_generated": self.ai_generated,
            "tags": self.tags,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MapMetadata:
        fmt_str = data.get("format", "unknown")
        try:
            fmt = MapFormat(fmt_str)
        except ValueError:
            fmt = MapFormat.UNKNOWN

        return cls(
            id=data.get("id", ""),
            file_path=data.get("file_path", ""),
            file_name=data.get("file_name", ""),
            file_size=data.get("file_size", 0),
            mtime=data.get("mtime", 0.0),
            title=data.get("title", "Unknown Title"),
            artist=data.get("artist", "Unknown Artist"),
            mapper=data.get("mapper", "Unknown Mapper"),
            difficulty=DifficultyTier.from_value(data.get("difficulty", 0)),
            difficulty_name=data.get("difficulty_name", "Unrated"),
            difficulty_rating=data.get("difficulty_rating", 0.0),
            bpm=data.get("bpm", 0.0),
            duration_ms=data.get("duration_ms", 0),
            note_count=data.get("note_count", 0),
            is_quantum=data.get("is_quantum", False),
            has_audio=data.get("has_audio", False),
            has_cover=data.get("has_cover", False),
            audio_ext=data.get("audio_ext", ""),
            format=fmt,
            format_version=data.get("format_version", 0),
            file_hash=data.get("file_hash", ""),
            content_hash=data.get("content_hash", ""),
            is_corrupt=data.get("is_corrupt", False),
            error_message=data.get("error_message", ""),
            is_duplicate=data.get("is_duplicate", False),
            duplicate_group_id=data.get("duplicate_group_id"),
            ai_generated=data.get("ai_generated", False),
            tags=list(data.get("tags", [])),
        )


@dataclass
class FilterCriteria:
    """Filter parameters passed to the search engine."""
    query: str = ""
    difficulty: Optional[DifficultyTier] = None
    status: str = "all"     # "all", "valid", "quantum", "duplicate", "corrupt"
    sort_by: str = "date"   # "date", "title", "artist", "mapper", "difficulty", "bpm", "notes", "size"
    sort_desc: bool = True

    # Advanced Filters
    min_bpm: Optional[float] = None
    max_bpm: Optional[float] = None
    min_notes: Optional[int] = None
    max_notes: Optional[int] = None
    allowed_formats: Optional[Set[str]] = None
    require_audio: bool = False
    require_cover: bool = False
    quantum_only: bool = False
    hide_corrupt: bool = False
    hide_duplicates: bool = False

    @property
    def is_advanced_active(self) -> bool:
        return any([
            self.min_bpm is not None,
            self.max_bpm is not None,
            self.min_notes is not None,
            self.max_notes is not None,
            self.allowed_formats is not None,
            self.require_audio,
            self.require_cover,
            self.quantum_only,
            self.hide_corrupt,
            self.hide_duplicates,
        ])


@dataclass
class DuplicateGroup:
    """Represents a set of duplicate beatmaps."""
    group_id: str
    match_reason: str  # "Exact file hash", "Identical chart / map ID"
    items: List[MapMetadata] = field(default_factory=list)

    @property
    def total_size(self) -> int:
        return sum(item.file_size for item in self.items)

    @property
    def wasted_size(self) -> int:
        """Space wasted by duplicates (total size minus the primary copy to keep)."""
        if len(self.items) <= 1:
            return 0
        return sum(item.file_size for item in self.items[1:])


@dataclass
class CleanerReport:
    """Diagnostic report generated by the Storage Cleaner."""
    total_files: int = 0
    duplicate_groups: List[DuplicateGroup] = field(default_factory=list)
    corrupted_files: List[MapMetadata] = field(default_factory=list)
    wasted_duplicate_bytes: int = 0
    wasted_corrupted_bytes: int = 0

    @property
    def total_reclaimable_bytes(self) -> int:
        return self.wasted_duplicate_bytes + self.wasted_corrupted_bytes

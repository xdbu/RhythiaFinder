"""
RhythiaFinder - Downloaders Models
Unified data models for online beatmaps, download queue tasks, and community source statuses.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Dict, Any

from src.core.models import DifficultyTier


class DownloadStatus(Enum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    PAUSED = "paused"
    EXTRACTING = "extracting"
    INSTALLING = "installing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class RemoteBeatmap:
    """
    Normalized representation of a beatmap hosted on community repositories or direct links.
    """
    id: str
    title: str
    artist: str
    mapper: str
    difficulty: DifficultyTier
    difficulty_name: str
    bpm: float
    note_count: int
    duration_ms: int
    is_quantum: bool
    file_size: int
    download_url: str
    cover_url: str = ""
    source: str = "Rhythia.com"
    download_count: int = 0
    rating: float = 5.0
    star_rating: float = 0.0
    status_label: str = ""
    tags: List[str] = field(default_factory=list)
    format_hint: str = "rhm"

    @property
    def formatted_duration(self) -> str:
        if self.duration_ms <= 0:
            return "--:--"
        sec = int(self.duration_ms / 1000)
        return f"{sec // 60:02d}:{sec % 60:02d}"

    @property
    def formatted_size(self) -> str:
        if self.file_size <= 0:
            return f"{self.format_hint.upper()}"
        mb = self.file_size / (1024 * 1024)
        return f"{mb:.1f} MB" if mb >= 1.0 else f"{self.file_size / 1024:.0f} KB"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "artist": self.artist,
            "mapper": self.mapper,
            "difficulty": int(self.difficulty),
            "difficulty_name": self.difficulty_name,
            "bpm": self.bpm,
            "note_count": self.note_count,
            "duration_ms": self.duration_ms,
            "is_quantum": self.is_quantum,
            "file_size": self.file_size,
            "download_url": self.download_url,
            "cover_url": self.cover_url,
            "source": self.source,
            "download_count": self.download_count,
            "rating": self.rating,
            "star_rating": self.star_rating,
            "status_label": self.status_label,
            "tags": self.tags,
            "format_hint": self.format_hint,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> RemoteBeatmap:
        diff_val = data.get("difficulty", 0)
        return cls(
            id=data.get("id", ""),
            title=data.get("title", "Unknown Title"),
            artist=data.get("artist", "Unknown Artist"),
            mapper=data.get("mapper", "Unknown Mapper"),
            difficulty=DifficultyTier.from_value(diff_val),
            difficulty_name=data.get("difficulty_name", DifficultyTier.from_value(diff_val).display_name),
            bpm=float(data.get("bpm", 0.0)),
            note_count=int(data.get("note_count", 0)),
            duration_ms=int(data.get("duration_ms", 0)),
            is_quantum=bool(data.get("is_quantum", False)),
            file_size=int(data.get("file_size", 0)),
            download_url=data.get("download_url", ""),
            cover_url=data.get("cover_url", ""),
            source=data.get("source", "Rhythia.com"),
            download_count=int(data.get("download_count", 0)),
            rating=float(data.get("rating", 5.0)),
            star_rating=float(data.get("star_rating", 0.0)),
            status_label=str(data.get("status_label", "")),
            tags=list(data.get("tags", [])),
            format_hint=data.get("format_hint", "rhm"),
        )


@dataclass
class DownloadTask:
    """
    Represents an active, queued, paused, failed, or finished download in the queue.
    """
    id: str
    remote_map: RemoteBeatmap
    status: DownloadStatus = DownloadStatus.QUEUED
    downloaded_bytes: int = 0
    total_bytes: int = 0
    speed_bytes_sec: float = 0.0
    temp_file: str = ""
    installed_file: str = ""
    error_message: str = ""
    created_at: float = field(default_factory=time.time)
    is_paused: bool = False
    is_cancelled: bool = False

    @property
    def title(self) -> str:
        return self.remote_map.title

    @property
    def artist(self) -> str:
        return self.remote_map.artist

    @property
    def mapper(self) -> str:
        return self.remote_map.mapper

    @property
    def url(self) -> str:
        return self.remote_map.download_url

    @property
    def artwork_path(self) -> str:
        return self.remote_map.cover_url

    @property
    def progress_pct(self) -> int:
        tot = self.total_bytes or self.remote_map.file_size
        if tot <= 0:
            return 100 if self.status == DownloadStatus.COMPLETED else 0
        return min(100, int((self.downloaded_bytes / tot) * 100))

    @property
    def formatted_speed(self) -> str:
        if self.status != DownloadStatus.DOWNLOADING or self.speed_bytes_sec <= 0:
            return ""
        mb_s = self.speed_bytes_sec / (1024 * 1024)
        if mb_s >= 0.1:
            return f"{mb_s:.1f} MB/s"
        return f"{self.speed_bytes_sec / 1024:.0f} KB/s"

    @property
    def formatted_transferred(self) -> str:
        cur_mb = self.downloaded_bytes / (1024 * 1024)
        tot = self.total_bytes or self.remote_map.file_size
        if tot <= 0:
            return f"{cur_mb:.1f} MB"
        tot_mb = tot / (1024 * 1024)
        return f"{cur_mb:.1f} / {tot_mb:.1f} MB"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "remote_map": self.remote_map.to_dict(),
            "status": self.status.value,
            "downloaded_bytes": self.downloaded_bytes,
            "total_bytes": self.total_bytes,
            "speed_bytes_sec": self.speed_bytes_sec,
            "temp_file": self.temp_file,
            "installed_file": self.installed_file,
            "error_message": self.error_message,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> DownloadTask:
        remote = RemoteBeatmap.from_dict(data.get("remote_map", {}))
        status_str = data.get("status", DownloadStatus.QUEUED.value)
        try:
            status = DownloadStatus(status_str)
        except ValueError:
            status = DownloadStatus.QUEUED
        return cls(
            id=data.get("id", ""),
            remote_map=remote,
            status=status,
            downloaded_bytes=int(data.get("downloaded_bytes", 0)),
            total_bytes=int(data.get("total_bytes", 0)),
            speed_bytes_sec=float(data.get("speed_bytes_sec", 0.0)),
            temp_file=data.get("temp_file", ""),
            installed_file=data.get("installed_file", ""),
            error_message=data.get("error_message", ""),
            created_at=float(data.get("created_at", time.time())),
        )


@dataclass
class SourceStatus:
    name: str
    display_name: str
    is_available: bool = True
    latency_ms: float = 0.0
    map_count: int = 0
    error_message: str = ""

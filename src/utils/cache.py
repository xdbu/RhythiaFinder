"""
RhythiaFinder - Fast Metadata & Thumbnail Cache
Provides persistent indexing using JSON with mtime invalidation, smart audio container detection,
thumbnail & audio preview caching, and automatic pruning of removed files.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Dict, Optional, Set, List
from src.core.models import MapMetadata
from src.utils.paths import get_cache_dir


def detect_audio_extension(audio_bytes: bytes) -> str:
    """Detects true audio container extension from header magic bytes (tolerates leading padding)."""
    if not audio_bytes or len(audio_bytes) < 16:
        return ".mp3"
    head = audio_bytes[:4096]
    if head.startswith(b"OggS") or b"OggS" in head[:256]:
        return ".ogg"
    if head.startswith(b"RIFF") and b"WAVE" in head[:16]:
        return ".wav"
    if head.startswith(b"fLaC") or b"fLaC" in head[:256]:
        return ".flac"
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return ".m4a"
    if head.startswith(b"ID3"):
        return ".mp3"
    # Scan for MP3 MPEG sync word (0xFF 0xE0..0xFF)
    for idx in range(min(len(head) - 1, 2048)):
        if head[idx] == 0xFF and (head[idx + 1] & 0xE0) == 0xE0:
            return ".mp3"
    return ".mp3"


def is_valid_audio_preview_file(path: Path) -> bool:
    """Verifies cached preview exists, has meaningful bytes, and matches known audio containers."""
    try:
        if not path.exists() or not path.is_file() or path.stat().st_size < 128:
            return False
        with open(path, "rb") as f:
            head = f.read(1024)
        if not head:
            return False
        ext = path.suffix.lower()
        if ext == ".ogg":
            return b"OggS" in head[:256]
        if ext == ".wav":
            return head.startswith(b"RIFF") and b"WAVE" in head[:16]
        if ext == ".flac":
            return b"fLaC" in head[:256]
        if ext == ".m4a":
            return len(head) >= 12 and head[4:8] == b"ftyp"
        if ext in (".mp3", ".opus", ".aac"):
            if head.startswith((b"ID3", b"OggS", b"RIFF", b"fLaC")):
                return True
            return any(head[i] == 0xFF and (head[i + 1] & 0xE0) == 0xE0 for i in range(len(head) - 1))
        return True
    except Exception:
        return False


class MetadataCache:
    """
    Caches parsed map metadata keyed by file path and modified time.
    Also manages thumbnail and audio preview extraction storage.
    """

    def __init__(self, cache_dir: Optional[str] = None):
        if cache_dir is None:
            self.cache_dir = get_cache_dir()
        else:
            self.cache_dir = Path(cache_dir)

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.thumbs_dir = self.cache_dir / "thumbnails"
        self.thumbs_dir.mkdir(parents=True, exist_ok=True)
        self.audio_cache_dir = self.cache_dir / "audio_previews"
        self.audio_cache_dir.mkdir(parents=True, exist_ok=True)
        self.index_file = self.cache_dir / "index.json"
        self._entries: Dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        if self.index_file.exists():
            try:
                with open(self.index_file, "r", encoding="utf-8") as f:
                    self._entries = json.load(f)
            except Exception:
                self._entries = {}

    def save(self) -> None:
        try:
            tmp = self.index_file.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._entries, f, indent=2)
            os.replace(tmp, self.index_file)
        except Exception:
            pass

    @staticmethod
    def _safe_cache_stem(map_id: str, fallback_prefix: str = "item") -> str:
        raw = str(map_id or "")
        safe_id = "".join(c for c in raw if c.isalnum() or c in ("-", "_"))
        if len(safe_id) >= 3:
            return safe_id
        digest = hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:12]
        return f"{fallback_prefix}_{digest}"

    def get(self, file_path: str, mtime: float, file_size: int) -> Optional[MapMetadata]:
        entry = self._entries.get(file_path)
        if not entry:
            return None
        if entry.get("mtime") == mtime and entry.get("file_size") == file_size:
            # Automatically refresh stale cached entries that suffered from old editor placeholder headers
            if (entry.get("artist", "").strip().lower() == "artist name"
                    or entry.get("title", "").strip().lower() == "song name"):
                return None
            meta = MapMetadata.from_dict(entry)
            # Reattach cached thumbnail
            for ext in (".png", ".jpg", ".webp"):
                thumb_path = self.get_thumbnail_path(meta.id, ext)
                if thumb_path.exists() and thumb_path.stat().st_size > 16:
                    meta.cover_path = str(thumb_path)
                    meta.has_cover = True
                    break

            # Reattach cached audio preview, prioritizing recorded audio_ext first
            candidate_exts: List[str] = []
            if meta.audio_ext:
                candidate_exts.append(meta.audio_ext)
            for ext in (".mp3", ".ogg", ".wav", ".flac", ".m4a", ".opus"):
                if ext not in candidate_exts:
                    candidate_exts.append(ext)

            meta.audio_path = None
            for ext in candidate_exts:
                aud_path = self.get_audio_path(meta.id, ext)
                if is_valid_audio_preview_file(aud_path):
                    meta.audio_path = str(aud_path)
                    meta.audio_ext = ext
                    meta.has_audio = True
                    break

            # If index claims has_audio=True but preview file is missing/corrupt on disk, invalidate cache hit so scanner re-extracts
            if entry.get("has_audio") and not meta.audio_path:
                return None

            return meta
        return None

    def put(self, meta: MapMetadata) -> None:
        self._entries[meta.file_path] = meta.to_dict()

    def remove(self, file_path: str) -> None:
        self._entries.pop(file_path, None)

    def prune_for_directory(self, directory: str, discovered_paths: Set[str]) -> None:
        """Removes stale cache entries belonging to `directory` that no longer exist on disk."""
        dir_prefix = str(Path(directory).resolve())
        to_remove = [
            p for p in self._entries.keys()
            if p.startswith(dir_prefix) and p not in discovered_paths
        ]
        for p in to_remove:
            del self._entries[p]

    def get_thumbnail_path(self, map_id: str, ext: str = ".png") -> Path:
        safe_id = self._safe_cache_stem(map_id, "thumb")
        return self.thumbs_dir / f"{safe_id}{ext}"

    def save_thumbnail(self, map_id: str, cover_bytes: bytes) -> Optional[str]:
        if not cover_bytes or len(cover_bytes) < 16:
            return None
        try:
            ext = ".jpg" if cover_bytes.startswith(b"\xff\xd8") else (".webp" if b"WEBP" in cover_bytes[:16] else ".png")
            path = self.get_thumbnail_path(map_id, ext)
            with open(path, "wb") as f:
                f.write(cover_bytes)
            return str(path)
        except Exception:
            return None

    def get_audio_path(self, map_id: str, ext: str = ".mp3") -> Path:
        safe_id = self._safe_cache_stem(map_id, "audio")
        return self.audio_cache_dir / f"{safe_id}{ext}"

    def save_audio_preview(self, map_id: str, audio_bytes: bytes) -> Optional[str]:
        if not audio_bytes or len(audio_bytes) < 64:
            return None
        try:
            ext = detect_audio_extension(audio_bytes)
            path = self.get_audio_path(map_id, ext)
            with open(path, "wb") as f:
                f.write(audio_bytes)
            return str(path)
        except Exception:
            return None

    def clear(self) -> None:
        self._entries.clear()
        self.save()

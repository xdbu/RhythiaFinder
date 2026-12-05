"""
RhythiaFinder - Local Directory & Game Scanner
Detects default Rhythia/Sound Space map paths and scans archives/folders asynchronously.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import List, Optional, Callable, Set

from PySide6.QtCore import QObject, QThread, Signal

from src.core.models import MapMetadata
from src.core.parser import MapParser
from src.utils.cache import MetadataCache
from src.utils.paths import get_sample_maps_dir


def find_default_rhythia_paths() -> List[str]:
    """
    Auto-discovers typical Rhythia (Godot 4 / C#) beatmap storage locations on Windows.
    """
    candidates = []
    appdata = os.environ.get("APPDATA", "")

    if appdata:
        p1 = Path(appdata) / "Rhythia" / "maps"
        if p1.exists():
            candidates.append(str(p1))

        p2 = Path(appdata) / "Godot" / "app_userdata" / "Rhythia" / "maps"
        if p2.exists():
            candidates.append(str(p2))

        p3 = Path(appdata) / "SoundSpacePlus" / "maps"
        if p3.exists():
            candidates.append(str(p3))

    local_samples = get_sample_maps_dir().resolve()
    if local_samples.exists():
        candidates.append(str(local_samples))

    return candidates


def _collect_map_targets(root_dir: Path, is_cancelled_fn: Optional[Callable[[], bool]] = None) -> List[Path]:
    """
    Collects all map files (.sspm, .zip, .osz, .rhm) and unpacked beatmap subdirectories.
    Prevents double-counting .sspm files inside an unpacked map folder.
    """
    target_exts = {".sspm", ".zip", ".osz", ".rhm"}
    dir_markers = {"map.json", "metadata.json", "meta.json", "map"}
    targets: List[Path] = []

    for current_root, dirs, files in os.walk(root_dir):
        if is_cancelled_fn and is_cancelled_fn():
            return []

        cur_path = Path(current_root)
        # Check if this subdirectory (other than root itself) is a self-contained unpacked map folder
        if cur_path != root_dir and any(f.lower() in dir_markers for f in files):
            targets.append(cur_path)
            dirs[:] = []  # Do not descend or double-index nested files
            continue

        for f in files:
            ext = Path(f).suffix.lower()
            if ext in target_exts:
                targets.append(cur_path / f)

    return targets


class ScannerWorker(QThread):
    """
    Background worker thread for non-blocking directory scanning.
    """
    progress = Signal(int, int, str)       # current, total, filename
    map_discovered = Signal(object)         # MapMetadata
    finished_scan = Signal(list, float)     # List[MapMetadata], elapsed_seconds
    failed = Signal(str)                    # error_message

    def __init__(self, directory: str, cache: Optional[MetadataCache] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.directory = directory
        self.cache = cache or MetadataCache()
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        try:
            start_time = time.time()
            dir_path = Path(self.directory).resolve()

            if not dir_path.exists() or not dir_path.is_dir():
                self.failed.emit(f"Directory not found: {self.directory}")
                return

            all_targets = _collect_map_targets(dir_path, lambda: self._is_cancelled)
            if self._is_cancelled:
                return

            total = len(all_targets)
            results: List[MapMetadata] = []
            discovered_paths: Set[str] = set()

            for i, target_path in enumerate(all_targets):
                if self._is_cancelled:
                    return

                file_str = str(target_path.resolve())
                discovered_paths.add(file_str)
                self.progress.emit(i + 1, total, target_path.name)

                # Check cache for files
                if target_path.is_file():
                    try:
                        st = target_path.stat()
                        cached = self.cache.get(file_str, st.st_mtime, st.st_size)
                        if cached:
                            results.append(cached)
                            self.map_discovered.emit(cached)
                            continue
                    except Exception:
                        pass

                meta = MapParser.parse(file_str, cache_manager=self.cache)
                self.cache.put(meta)
                results.append(meta)
                self.map_discovered.emit(meta)

            self.cache.prune_for_directory(str(dir_path), discovered_paths)
            self.cache.save()
            elapsed = time.time() - start_time
            self.finished_scan.emit(results, elapsed)

        except Exception as e:
            self.failed.emit(str(e))


class DirectoryScanner:
    """
    Synchronous scanning helper (useful for scripts, unit tests, and CLI).
    """

    def __init__(self, cache: Optional[MetadataCache] = None):
        self.cache = cache or MetadataCache()

    def scan(self, directory: str, progress_callback: Optional[Callable[[int, int, str], None]] = None) -> List[MapMetadata]:
        dir_path = Path(directory).resolve()
        if not dir_path.exists() or not dir_path.is_dir():
            return []

        all_targets = _collect_map_targets(dir_path)
        total = len(all_targets)
        results: List[MapMetadata] = []
        discovered_paths: Set[str] = set()

        for i, target_path in enumerate(all_targets):
            file_str = str(target_path.resolve())
            discovered_paths.add(file_str)
            if progress_callback:
                progress_callback(i + 1, total, target_path.name)

            if target_path.is_file():
                try:
                    st = target_path.stat()
                    cached = self.cache.get(file_str, st.st_mtime, st.st_size)
                    if cached:
                        results.append(cached)
                        continue
                except Exception:
                    pass

            meta = MapParser.parse(file_str, cache_manager=self.cache)
            self.cache.put(meta)
            results.append(meta)

        self.cache.prune_for_directory(str(dir_path), discovered_paths)
        self.cache.save()
        return results

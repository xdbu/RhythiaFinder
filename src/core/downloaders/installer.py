"""
RhythiaFinder - Beatmap Installer
Handles safe validation, Zip-Slip protected extraction for wrapper ZIPs containing .sspm,
duplicate resolution, atomic installation, and instant cache synchronization.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

from src.core.downloaders.archive_handler import ArchiveHandler, SecurityException
from src.core.downloaders.models import RemoteBeatmap
from src.core.downloaders.validator import BeatmapValidator
from src.core.models import MapMetadata
from src.core.parser import MapParser
from src.utils.cache import MetadataCache
from src.utils.file_utils import calculate_file_hash


class DuplicatePolicy(Enum):
    OVERWRITE = "overwrite"
    RENAME = "rename"
    SKIP = "skip"


@dataclass
class InstallResult:
    success: bool
    message: str
    destination_path: str = ""
    metadata: Optional[MapMetadata] = None
    is_duplicate: bool = False


class BeatmapInstaller:
    def __init__(
        self,
        target_directory: str,
        cache: Optional[MetadataCache] = None,
        duplicate_policy: DuplicatePolicy = DuplicatePolicy.RENAME
    ):
        self.target_dir = Path(target_directory)
        self.target_dir.mkdir(parents=True, exist_ok=True)
        self.cache = cache or MetadataCache()
        self.duplicate_policy = duplicate_policy

    def set_target_directory(self, target_directory: str):
        self.target_dir = Path(target_directory)
        self.target_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def sanitize_filename(name: str) -> str:
        clean = re.sub(r'[<>:"/\\|?*]', '_', name).strip().rstrip(".")
        return clean or "beatmap"

    def install(
        self,
        source_path: str,
        remote_map: Optional[RemoteBeatmap] = None
    ) -> InstallResult:
        src = Path(source_path)
        if not src.exists():
            return InstallResult(success=False, message="Source file does not exist on disk")

        # Step 1: Pre-validation
        valid, msg, pre_meta = BeatmapValidator.validate_file(source_path)
        if not valid:
            return InstallResult(success=False, message=f"Validation failed: {msg}")

        temp_extract_dir: Optional[str] = None
        install_src = source_path

        try:
            with open(source_path, "rb") as f:
                magic = f.read(4)

            if magic.startswith(b"SS+m"):
                ext = ".sspm"
            elif magic.startswith(b"PK\x03\x04"):
                is_rhm, has_sspm, inner_sspm = ArchiveHandler.inspect_bundle(source_path)
                if has_sspm and inner_sspm and not is_rhm:
                    # Extract wrapped .sspm safely with Zip Slip protection
                    temp_extract_dir = tempfile.mkdtemp(prefix="rf_unpack_")
                    try:
                        extracted = ArchiveHandler.safe_extract(source_path, temp_extract_dir)
                    except SecurityException as se:
                        return InstallResult(success=False, message=str(se))
                    sspm_candidates = [p for p in extracted if p.suffix.lower() == ".sspm"]
                    if sspm_candidates:
                        install_src = str(sspm_candidates[0])
                        valid2, msg2, pre_meta2 = BeatmapValidator.validate_file(install_src)
                        if not valid2:
                            return InstallResult(success=False, message=f"Inner SSPM invalid: {msg2}")
                        pre_meta = pre_meta2
                        ext = ".sspm"
                    else:
                        ext = ".zip"
                else:
                    orig_name = Path(remote_map.download_url if remote_map else source_path).name.lower()
                    ext = ".rhm" if (is_rhm or ".rhm" in orig_name) else ".zip"
            else:
                ext = src.suffix or ".sspm"

            artist = pre_meta.artist if (pre_meta and pre_meta.artist != "Unknown Artist") else (remote_map.artist if remote_map else "Unknown Artist")
            title = pre_meta.title if (pre_meta and pre_meta.title != "Unknown Title") else (remote_map.title if remote_map else src.stem)

            base_filename = self.sanitize_filename(f"{artist} - {title}")
            target_filename = f"{base_filename}{ext}"
            destination = self.target_dir / target_filename

            # Step 3: Duplicate detection
            src_hash = calculate_file_hash(install_src)
            is_duplicate = False

            if destination.exists():
                dest_hash = calculate_file_hash(str(destination))
                if dest_hash == src_hash:
                    is_duplicate = True
                    if self.duplicate_policy == DuplicatePolicy.SKIP:
                        meta = MapParser.parse(str(destination), cache_manager=self.cache)
                        self.cache.put(meta)
                        self.cache.save()
                        return InstallResult(
                            success=True,
                            message="Beatmap already exists (identical file skipped)",
                            destination_path=str(destination),
                            metadata=meta,
                            is_duplicate=True
                        )

            if destination.exists() and self.duplicate_policy == DuplicatePolicy.RENAME:
                counter = 1
                while destination.exists():
                    destination = self.target_dir / f"{base_filename} ({counter}){ext}"
                    counter += 1

            # Step 4: Atomic installation via staging
            self.target_dir.mkdir(parents=True, exist_ok=True)
            staging_dest = destination.with_suffix(f".tmp_{os.getpid()}")

            try:
                shutil.copy2(install_src, staging_dest)
                if destination.exists() and self.duplicate_policy == DuplicatePolicy.OVERWRITE:
                    destination.unlink()
                os.replace(staging_dest, destination)
            except Exception as e:
                if staging_dest.exists():
                    try:
                        staging_dest.unlink()
                    except Exception:
                        pass
                return InstallResult(success=False, message=f"Failed to place file into library: {str(e)}")

            # Step 5: Post-install parsing and instant cache synchronization
            installed_meta = MapParser.parse(str(destination), cache_manager=self.cache)
            if installed_meta.is_corrupt:
                try:
                    destination.unlink()
                except Exception:
                    pass
                return InstallResult(
                    success=False,
                    message=f"Installed file is corrupt: {installed_meta.error_message}"
                )

            self.cache.put(installed_meta)
            self.cache.save()

            return InstallResult(
                success=True,
                message="Installed successfully",
                destination_path=str(destination),
                metadata=installed_meta,
                is_duplicate=is_duplicate
            )
        finally:
            if temp_extract_dir and os.path.exists(temp_extract_dir):
                shutil.rmtree(temp_extract_dir, ignore_errors=True)

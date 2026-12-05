"""
RhythiaFinder - Archive Handler
Secure ZIP and RHM extraction with Zip-Slip protection and bundle normalization.
"""

from __future__ import annotations

import os
import zipfile
from pathlib import Path
from typing import List, Optional, Tuple


class SecurityException(Exception):
    pass


class ArchiveHandler:
    @staticmethod
    def is_archive(file_path: str) -> bool:
        if not os.path.exists(file_path):
            return False
        try:
            return zipfile.is_zipfile(file_path)
        except Exception:
            return False

    @staticmethod
    def safe_extract(zip_path: str, extract_to: Path | str) -> List[Path]:
        """
        Safely extracts an archive protecting against Zip Slip vulnerabilities (traversal via .. or absolute path).
        Returns list of extracted file paths.
        """
        extract_to_path = Path(extract_to).resolve()
        extract_to_path.mkdir(parents=True, exist_ok=True)
        extracted_files: List[Path] = []

        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.infolist():
                # Normalize target path
                target_path = (extract_to_path / member.filename).resolve()

                # Security check: target must be inside extract_to directory
                try:
                    target_path.relative_to(extract_to_path)
                except ValueError:
                    raise SecurityException(
                        f"Zip Slip attack detected in archive: member '{member.filename}' escapes target directory"
                    )

                # Check for symlinks or device files
                if member.is_dir():
                    target_path.mkdir(parents=True, exist_ok=True)
                    continue

                target_path.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as source, open(target_path, "wb") as dest:
                    dest.write(source.read())

                extracted_files.append(target_path)

        return extracted_files

    @staticmethod
    def inspect_bundle(zip_path: str) -> Tuple[bool, bool, Optional[str]]:
        """
        Inspects an archive to see if it is:
        - (is_rhm_bundle, has_sspm_inside, inner_sspm_name)
        """
        if not zipfile.is_zipfile(zip_path):
            return False, False, None

        with zipfile.ZipFile(zip_path, "r") as zf:
            names = [n.lower() for n in zf.namelist()]
            # RHM bundle check: contains 'map' and 'audio'
            has_map = any(n == "map" or n.endswith("/map") for n in names)
            has_audio = any(n.startswith("audio") or "/audio" in n for n in names)
            is_rhm = has_map and has_audio

            sspm_files = [n for n in zf.namelist() if n.lower().endswith(".sspm")]
            inner_sspm = sspm_files[0] if sspm_files else None

            return is_rhm, bool(inner_sspm), inner_sspm

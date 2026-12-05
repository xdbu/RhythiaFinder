"""
RhythiaFinder - Beatmap File Validator
Verifies file completeness, magic bytes, integrity and parseability.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Tuple, Optional

from src.core.parser import MapParser
from src.core.models import MapMetadata


class BeatmapValidator:
    @staticmethod
    def validate_file(file_path: str) -> Tuple[bool, str, Optional[MapMetadata]]:
        """
        Validates downloaded file:
        1. Checks existence and size.
        2. Validates magic bytes (SS+m for SSPM, PK for ZIP/RHM).
        3. Parses with MapParser to ensure integrity.
        Returns: (is_valid, message, parsed_metadata)
        """
        p = Path(file_path)
        if not p.exists():
            return False, "File does not exist on disk", None

        size = p.stat().st_size
        if size < 64:
            return False, f"File too small ({size} bytes) - download incomplete or empty", None

        # Check binary magic bytes
        with open(file_path, "rb") as f:
            header = f.read(16)

        is_sspm = header.startswith(b"SS+m")
        is_zip = header.startswith(b"PK\x03\x04")

        if not (is_sspm or is_zip):
            return False, f"Invalid format: file header {header[:4]!r} does not match SSPM (SS+m) or RHM/ZIP (PK)", None

        # Parse with MapParser
        try:
            meta = MapParser.parse(file_path)
            if meta.is_corrupt:
                return False, f"Chart validation error: {meta.error_message}", meta
            return True, "File verified successfully", meta
        except Exception as e:
            return False, f"Parser exception: {str(e)}", None

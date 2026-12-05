"""
RhythiaFinder - Storage Cleaner
Detects and organizes duplicate beatmaps and broken/corrupted files.
Provides safe deletion with Windows Recycle Bin integration.
"""

from __future__ import annotations

import os
from collections import defaultdict
from typing import List, Dict, Tuple, Optional

from src.core.models import MapMetadata, CleanerReport, DuplicateGroup
from src.utils.file_utils import send_to_recycle_bin


class StorageCleaner:
    """
    Analyzes an indexed list of beatmaps to identify duplicates and corrupted files.
    """

    @staticmethod
    def analyze(maps: List[MapMetadata]) -> CleanerReport:
        report = CleanerReport(total_files=len(maps))
        
        # 1. Detect corrupted files
        corrupted = [m for m in maps if m.is_corrupt]
        report.corrupted_files = corrupted
        report.wasted_corrupted_bytes = sum(m.file_size for m in corrupted)

        # 2. Detect duplicates
        valid_maps = [m for m in maps if not m.is_corrupt]
        
        # Group by content hash / note hash if present, otherwise by normalized title + artist + notes
        duplicate_groups_dict: Dict[str, List[MapMetadata]] = defaultdict(list)

        for m in valid_maps:
            # Primary key: content_hash (note SHA-1 or map_id)
            if m.content_hash and len(m.content_hash) >= 8:
                key = f"content_{m.content_hash}"
            elif m.file_hash:
                key = f"file_{m.file_hash}"
            else:
                norm_title = m.title.lower().strip()
                norm_artist = m.artist.lower().strip()
                key = f"meta_{norm_artist}_{norm_title}_{m.note_count}_{round(m.bpm)}"
            
            duplicate_groups_dict[key].append(m)

        groups: List[DuplicateGroup] = []
        wasted_dup_bytes = 0

        for key, group_maps in duplicate_groups_dict.items():
            if len(group_maps) > 1:
                # Mark duplicates
                match_reason = "Exact File Hash" if key.startswith("file_") else "Identical Beatmap & Notes"
                
                # Sort group: keep the one with shortest/cleanest filename or oldest mtime first
                sorted_items = sorted(
                    group_maps,
                    key=lambda x: (len(x.file_name), x.mtime)
                )

                # Primary copy
                sorted_items[0].is_duplicate = False
                sorted_items[0].duplicate_group_id = key

                # Duplicate copies
                for dup in sorted_items[1:]:
                    dup.is_duplicate = True
                    dup.duplicate_group_id = key
                    wasted_dup_bytes += dup.file_size

                dup_group = DuplicateGroup(
                    group_id=key,
                    match_reason=match_reason,
                    items=sorted_items
                )
                groups.append(dup_group)

        report.duplicate_groups = groups
        report.wasted_duplicate_bytes = wasted_dup_bytes

        return report

    @staticmethod
    def clean_files(file_paths: List[str]) -> Tuple[int, List[str]]:
        """
        Moves the requested files to the Windows Recycle Bin.
        Returns: (successful_count, list_of_errors)
        """
        success_count = 0
        errors = []

        for path in file_paths:
            ok, msg = send_to_recycle_bin(path)
            if ok:
                success_count += 1
            else:
                errors.append(f"{path}: {msg}")

        return success_count, errors

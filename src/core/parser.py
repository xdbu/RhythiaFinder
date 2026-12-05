"""
RhythiaFinder - Map Parser
High-performance parser for SSPM (v1, v2), ZIP containers, and folder-based beatmaps.
Extracts Song Title, Artist, Mapper, Difficulty, BPM, Cover, Audio, and detects corruption.
"""

from __future__ import annotations

import io
import json
import os
import re
import zipfile
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any

from src.core.models import MapMetadata, DifficultyTier, MapFormat
from src.utils.bpm_detector import calculate_bpm_from_notes, extract_bpm_from_text
from src.utils.cache import detect_audio_extension
from src.utils.file_utils import calculate_file_hash

_PLACEHOLDER_NAMES = {
    "", "artist name - song name", "artist - song", "artist name", "song name",
    "unknown artist", "unknown song", "unknown title", "untitled", "track",
}


class MapParser:
    """
    Parses Rhythia / Sound Space map files and directories.
    Extracts complete metadata and flags corruption.
    """

    @staticmethod
    def parse(file_or_dir_path: str, cache_manager: Optional[Any] = None) -> MapMetadata:
        path = Path(file_or_dir_path).resolve()
        file_path_str = str(path)
        file_name = path.name
        
        if not path.exists():
            return MapMetadata(
                id=file_name,
                file_path=file_path_str,
                file_name=file_name,
                file_size=0,
                mtime=0,
                is_corrupt=True,
                error_message="File or folder does not exist"
            )

        if path.is_dir():
            return MapParser._parse_directory_map(path, cache_manager)

        file_size = path.stat().st_size
        mtime = path.stat().st_mtime

        # Check empty file
        if file_size == 0:
            return MapMetadata(
                id=file_name,
                file_path=file_path_str,
                file_name=file_name,
                file_size=0,
                mtime=mtime,
                is_corrupt=True,
                error_message="Corrupted file: 0 bytes (empty file)"
            )

        ext = path.suffix.lower()

        if ext == ".sspm":
            return MapParser._parse_sspm(path, cache_manager)
        elif ext in (".zip", ".osz", ".rhm"):
            return MapParser._parse_zip(path, cache_manager)
        elif ext == ".txt":
            return MapParser._parse_text_chart(path)
        else:
            # Fallback to binary magic byte inspection (e.g. for .part/.download staging files)
            try:
                with open(path, "rb") as f:
                    header = f.read(8)
                if header.startswith(b"SS+m"):
                    return MapParser._parse_sspm(path, cache_manager)
                if header.startswith(b"PK\x03\x04"):
                    return MapParser._parse_zip(path, cache_manager)
            except Exception:
                pass
            return MapMetadata(
                id=file_name,
                file_path=file_path_str,
                file_name=file_name,
                file_size=file_size,
                mtime=mtime,
                is_corrupt=True,
                error_message=f"Unsupported file format: {ext}"
            )

    @staticmethod
    def _split_artist_and_title(raw_title: str, raw_song: str = "", fallback_stem: str = "") -> Tuple[str, str]:
        """
        Intelligently separates 'Artist - Song' into Artist and Title.
        Skips default editor placeholder strings such as 'Artist Name - Song Name'.
        """
        rt = (raw_title or "").strip()
        rs = (raw_song or "").strip()

        rt_valid = rt.lower() not in _PLACEHOLDER_NAMES
        rs_valid = rs.lower() not in _PLACEHOLDER_NAMES

        if rs_valid and " - " in rs:
            candidate = rs
        elif rt_valid and " - " in rt:
            candidate = rt
        elif rs_valid and " by " in rs.lower():
            candidate = rs
        elif rt_valid:
            candidate = rt
        elif rs_valid:
            candidate = rs
        else:
            candidate = fallback_stem.replace("_", " ").strip()

        if " - " in candidate:
            parts = candidate.split(" - ", 1)
            artist = parts[0].strip()
            title = parts[1].strip()
            if artist.lower() in _PLACEHOLDER_NAMES:
                artist = "Unknown Artist"
            if title.lower() in _PLACEHOLDER_NAMES and rt_valid:
                title = rt
            return artist or "Unknown Artist", title or candidate
        elif " by " in candidate.lower():
            parts = re.split(r'\s+by\s+', candidate, flags=re.IGNORECASE)
            title = parts[0].strip()
            artist = parts[1].strip() if len(parts) > 1 else "Unknown Artist"
            return artist or "Unknown Artist", title or "Unknown Title"

        # Fallback
        return "Unknown Artist", candidate.strip() or "Unknown Title"

    @staticmethod
    def _parse_sspm(path: Path, cache_manager: Optional[Any] = None) -> MapMetadata:
        file_path_str = str(path)
        file_size = path.stat().st_size
        mtime = path.stat().st_mtime
        file_hash = calculate_file_hash(file_path_str)

        try:
            with open(path, "rb") as f:
                header_bytes = f.read(10)
                if len(header_bytes) < 6:
                    return MapMetadata(
                        id=path.stem,
                        file_path=file_path_str,
                        file_name=path.name,
                        file_size=file_size,
                        mtime=mtime,
                        file_hash=file_hash,
                        is_corrupt=True,
                        error_message="Corrupted header: file truncated (< 6 bytes)"
                    )
                
                sig = header_bytes[0:4]
                if sig != b"SS+m":
                    return MapMetadata(
                        id=path.stem,
                        file_path=file_path_str,
                        file_name=path.name,
                        file_size=file_size,
                        mtime=mtime,
                        file_hash=file_hash,
                        is_corrupt=True,
                        error_message=f"Invalid signature: expected 'SS+m', got {repr(sig)}"
                    )

                version = int.from_bytes(header_bytes[4:6], "little")
                format_type = MapFormat.SSPM_V2 if version == 2 else MapFormat.SSPM_V1
        except Exception as e:
            return MapMetadata(
                id=path.stem,
                file_path=file_path_str,
                file_name=path.name,
                file_size=file_size,
                mtime=mtime,
                file_hash=file_hash,
                is_corrupt=True,
                error_message=f"I/O error reading header: {str(e)}"
            )

        # Parse map content using pysspm_rhythia
        try:
            import pysspm_rhythia as pysspm
            parsed = pysspm.read_sspm(file_path_str)

            # Metadata extraction
            raw_map_name = getattr(parsed, "map_name", "") or path.stem
            raw_song_name = getattr(parsed, "song_name", "") or ""
            artist, title = MapParser._split_artist_and_title(raw_map_name, raw_song_name, fallback_stem=path.stem)

            mappers_list = getattr(parsed, "mappers", []) or []
            mapper = ", ".join(mappers_list) if isinstance(mappers_list, list) else str(mappers_list)
            if not mapper:
                mapper = "Unknown Mapper"

            diff_val = getattr(parsed, "difficulty", 0)
            diff_tier = DifficultyTier.from_value(diff_val)
            diff_name = str(diff_val).split(".")[-1].capitalize() if hasattr(diff_val, "name") else diff_tier.display_name

            notes = getattr(parsed, "notes", []) or []
            note_count = len(notes)
            is_quantum = bool(getattr(parsed, "quantum", False) or getattr(parsed, "is_quantum", False))

            # Duration calculation from last note
            duration_ms = 0
            if notes:
                try:
                    last_note = max(notes, key=lambda n: n[2] if len(n) >= 3 else 0)
                    duration_ms = int(last_note[2]) if len(last_note) >= 3 else 0
                except Exception:
                    duration_ms = 0

            # Hashes
            note_hash = getattr(parsed, "note_hash", b"")
            content_hash = note_hash.hex() if isinstance(note_hash, bytes) and note_hash else getattr(parsed, "map_id", "") or file_hash
            map_id = getattr(parsed, "map_id", "") or content_hash or path.stem

            # BPM calculation (explicit metadata -> text -> mathematical note analysis)
            bpm = getattr(parsed, "bpm", None) or extract_bpm_from_text(raw_map_name) or extract_bpm_from_text(raw_song_name)
            if not bpm and notes:
                bpm = calculate_bpm_from_notes(notes)

            # Quantum detection fallback if not flagged in header
            if not is_quantum and notes:
                try:
                    for n in notes[:200]:
                        nx, ny = float(n[0]), float(n[1])
                        if abs(nx - round(nx)) > 1e-4 or abs(ny - round(ny)) > 1e-4:
                            is_quantum = True
                            break
                except Exception:
                    pass

            # Assets
            cover_bytes = getattr(parsed, "cover_bytes", b"")
            audio_bytes = getattr(parsed, "audio_bytes", b"")
            has_cover = bool(cover_bytes and len(cover_bytes) > 32)
            has_audio = bool(audio_bytes and len(audio_bytes) > 128)

            cover_path = None
            audio_path = None
            audio_ext = detect_audio_extension(audio_bytes) if has_audio else ""
            if cache_manager:
                if has_cover:
                    cover_path = cache_manager.save_thumbnail(map_id, cover_bytes)
                if has_audio:
                    audio_path = cache_manager.save_audio_preview(map_id, audio_bytes)
                    if audio_path:
                        audio_ext = Path(audio_path).suffix

            ai_gen = bool(getattr(parsed, "ai_generated", False))

            return MapMetadata(
                id=map_id,
                file_path=file_path_str,
                file_name=path.name,
                file_size=file_size,
                mtime=mtime,
                title=title,
                artist=artist,
                mapper=mapper,
                difficulty=diff_tier,
                difficulty_name=diff_name,
                bpm=bpm or 0.0,
                duration_ms=duration_ms,
                note_count=note_count,
                is_quantum=is_quantum,
                has_audio=has_audio,
                has_cover=has_cover,
                audio_ext=audio_ext,
                cover_path=cover_path,
                audio_path=audio_path,
                format=format_type,
                format_version=version,
                file_hash=file_hash,
                content_hash=content_hash,
                is_corrupt=False,
                ai_generated=ai_gen
            )

        except Exception as e:
            # Parsing error in body
            return MapMetadata(
                id=path.stem,
                file_path=file_path_str,
                file_name=path.name,
                file_size=file_size,
                mtime=mtime,
                file_hash=file_hash,
                format=format_type,
                format_version=version,
                is_corrupt=True,
                error_message=f"Parser failure in SSPM body: {str(e)}"
            )

    @staticmethod
    def _parse_zip(path: Path, cache_manager: Optional[Any] = None) -> MapMetadata:
        file_path_str = str(path)
        file_size = path.stat().st_size
        mtime = path.stat().st_mtime
        file_hash = calculate_file_hash(file_path_str)

        try:
            if not zipfile.is_zipfile(path):
                return MapMetadata(
                    id=path.stem,
                    file_path=file_path_str,
                    file_name=path.name,
                    file_size=file_size,
                    mtime=mtime,
                    file_hash=file_hash,
                    format=MapFormat.ZIP_ARCHIVE,
                    is_corrupt=True,
                    error_message="Corrupted archive: Not a valid ZIP file"
                )

            with zipfile.ZipFile(path, "r") as zf:
                # Test archive integrity
                bad_file = zf.testzip()
                if bad_file:
                    return MapMetadata(
                        id=path.stem,
                        file_path=file_path_str,
                        file_name=path.name,
                        file_size=file_size,
                        mtime=mtime,
                        file_hash=file_hash,
                        format=MapFormat.ZIP_ARCHIVE,
                        is_corrupt=True,
                        error_message=f"Corrupted archive member (CRC check failed): {bad_file}"
                    )

                names = zf.namelist()
                # Check if it contains an .sspm inside
                sspm_inside = [n for n in names if n.lower().endswith(".sspm")]
                if sspm_inside:
                    try:
                        import pysspm_rhythia as pysspm
                        sspm_data = zf.read(sspm_inside[0])
                        parsed = pysspm.read_sspm(io.BytesIO(sspm_data))

                        raw_name = getattr(parsed, "map_name", "") or path.stem
                        raw_song = getattr(parsed, "song_name", "") or ""
                        artist, title = MapParser._split_artist_and_title(raw_name, raw_song, fallback_stem=path.stem)
                        mappers_list = getattr(parsed, "mappers", []) or []
                        mapper = ", ".join(mappers_list) if isinstance(mappers_list, list) else str(mappers_list)
                        diff_val = getattr(parsed, "difficulty", 0)
                        diff_tier = DifficultyTier.from_value(diff_val)
                        notes = getattr(parsed, "notes", []) or []
                        is_quantum = bool(getattr(parsed, "quantum", False) or getattr(parsed, "is_quantum", False))

                        duration_ms = 0
                        if notes:
                            try:
                                last_note = max(notes, key=lambda n: n[2] if len(n) >= 3 else 0)
                                duration_ms = int(last_note[2]) if len(last_note) >= 3 else 0
                            except Exception:
                                pass

                        cover_bytes = getattr(parsed, "cover_bytes", b"")
                        audio_bytes = getattr(parsed, "audio_bytes", b"")
                        map_id = getattr(parsed, "map_id", "") or file_hash[:16]

                        cover_path = None
                        audio_path = None
                        audio_ext = detect_audio_extension(audio_bytes) if (audio_bytes and len(audio_bytes) > 64) else ""
                        if cache_manager:
                            if cover_bytes and len(cover_bytes) > 32:
                                cover_path = cache_manager.save_thumbnail(map_id, cover_bytes)
                            if audio_bytes and len(audio_bytes) > 64:
                                audio_path = cache_manager.save_audio_preview(map_id, audio_bytes)
                                if audio_path:
                                    audio_ext = Path(audio_path).suffix

                        bpm = getattr(parsed, "bpm", None) or extract_bpm_from_text(raw_name) or extract_bpm_from_text(raw_song)
                        if not bpm and notes:
                            bpm = calculate_bpm_from_notes(notes)

                        return MapMetadata(
                            id=map_id,
                            file_path=file_path_str,
                            file_name=path.name,
                            file_size=file_size,
                            mtime=mtime,
                            title=title,
                            artist=artist,
                            mapper=mapper or "Unknown Mapper",
                            difficulty=diff_tier,
                            difficulty_name=diff_tier.display_name,
                            bpm=bpm or 0.0,
                            duration_ms=duration_ms,
                            note_count=len(notes),
                            is_quantum=is_quantum,
                            has_audio=bool(audio_bytes and len(audio_bytes) > 64),
                            has_cover=bool(cover_bytes and len(cover_bytes) > 32),
                            audio_ext=audio_ext,
                            cover_path=cover_path,
                            audio_path=audio_path,
                            format=MapFormat.ZIP_ARCHIVE,
                            format_version=int(getattr(parsed, "version", 2) or 2),
                            file_hash=file_hash,
                            content_hash=file_hash,
                            is_corrupt=False
                        )
                    except Exception:
                        pass

                # Check for Rhythia native .rhm structure or JSON chart (map, map.json, metadata.json)
                json_files = [n for n in names if os.path.basename(n).lower() in ("map", "map.json", "metadata.json", "meta.json")]
                if json_files:
                    try:
                        map_entry = json_files[0]
                        meta_data = json.loads(zf.read(map_entry).decode("utf-8", errors="ignore"))

                        raw_title = meta_data.get("Title") or meta_data.get("title") or meta_data.get("name") or path.stem
                        raw_song = meta_data.get("SongName") or meta_data.get("song_name") or ""
                        explicit_artist = meta_data.get("Artist") or meta_data.get("artist")
                        if explicit_artist:
                            artist = str(explicit_artist).strip() or "Unknown Artist"
                            title = str(raw_title).strip()
                        else:
                            artist, title = MapParser._split_artist_and_title(raw_title, raw_song)

                        mappers_raw = meta_data.get("Mappers") or meta_data.get("mappers") or meta_data.get("mapper") or meta_data.get("creator") or "Community Mapper"
                        mapper = ", ".join(str(x) for x in mappers_raw) if isinstance(mappers_raw, list) else str(mappers_raw)

                        diff_val = meta_data.get("Difficulty") if "Difficulty" in meta_data else meta_data.get("difficulty", 0)
                        diff_tier = DifficultyTier.from_value(diff_val)
                        custom_diff = meta_data.get("CustomDifficultyName") or ""
                        diff_display = custom_diff.strip() if custom_diff.strip() else diff_tier.display_name
                        star_rating = float(meta_data.get("StarRating") or meta_data.get("star_rating") or 0.0)

                        notes = meta_data.get("Notes") or meta_data.get("notes") or []
                        note_count = len(notes)

                        # Quantum detection for .rhm dict notes or header flag
                        is_quantum = bool(meta_data.get("Quantum") or meta_data.get("is_quantum") or False)
                        if not is_quantum and notes:
                            for n in notes[:200]:
                                try:
                                    if isinstance(n, dict):
                                        nx = float(n.get("X", n.get("x", 0)))
                                        ny = float(n.get("Y", n.get("y", 0)))
                                    elif isinstance(n, (list, tuple)) and len(n) >= 2:
                                        nx, ny = float(n[0]), float(n[1])
                                    else:
                                        continue
                                    if abs(nx - round(nx)) > 1e-4 or abs(ny - round(ny)) > 1e-4:
                                        is_quantum = True
                                        break
                                except Exception:
                                    pass

                        # Duration: Rhythia .rhm stores 'Duration' already in milliseconds!
                        raw_dur = float(meta_data.get("Duration") or meta_data.get("duration") or meta_data.get("duration_ms") or 0.0)
                        is_rhm_schema = ("OnlineId" in meta_data) or ("LegacyId" in meta_data) or ("SongName" in meta_data) or (path.suffix.lower() == ".rhm")
                        if raw_dur > 0:
                            if is_rhm_schema or "duration_ms" in meta_data or raw_dur > 1000.0:
                                duration_ms = int(raw_dur)
                            else:
                                duration_ms = int(raw_dur * 1000.0)
                        else:
                            duration_ms = 0

                        if duration_ms == 0 and notes:
                            last_ts = 0
                            for n in notes:
                                ts = 0
                                if isinstance(n, dict):
                                    ts = int(float(n.get("Time", n.get("time", 0))))
                                elif isinstance(n, (list, tuple)) and len(n) >= 3:
                                    ts = int(n[2])
                                if ts > last_ts:
                                    last_ts = ts
                            duration_ms = last_ts

                        bpm = float(meta_data.get("BPM") or meta_data.get("bpm") or 0.0)
                        if bpm == 0.0:
                            bpm = extract_bpm_from_text(raw_title) or extract_bpm_from_text(raw_song) or 0.0
                        if bpm == 0.0 and notes:
                            bpm = calculate_bpm_from_notes(notes)

                        # Assets: cover & audio (supports mp3, ogg, wav, flac, m4a, opus & extensionless 'audio')
                        cover_files = [
                            n for n in names
                            if os.path.basename(n).lower() in ("cover", "cover.png", "cover.jpg", "cover.jpeg", "cover.webp", "image.png", "image.jpg")
                        ]
                        audio_files = [
                            n for n in names
                            if os.path.basename(n).lower() in (
                                "audio", "audio.mp3", "audio.ogg", "audio.wav", "audio.flac", "audio.m4a", "audio.opus",
                                "song", "song.mp3", "song.ogg", "song.wav", "song.flac", "song.m4a", "song.opus",
                            )
                        ]
                        if not audio_files:
                            audio_files = [
                                n for n in names
                                if Path(n).suffix.lower() in (".mp3", ".ogg", ".wav", ".flac", ".m4a", ".opus")
                            ]

                        map_id = str(meta_data.get("LegacyId") or meta_data.get("OnlineId") or file_hash[:16] or path.stem)
                        cover_path = None
                        has_cover = False
                        if cover_files:
                            cover_bytes = zf.read(cover_files[0])
                            if len(cover_bytes) > 32:
                                has_cover = True
                                if cache_manager:
                                    cover_path = cache_manager.save_thumbnail(map_id, cover_bytes)

                        audio_path = None
                        has_audio = False
                        audio_ext = ""
                        if audio_files:
                            audio_bytes = zf.read(audio_files[0])
                            if len(audio_bytes) > 64:
                                has_audio = True
                                audio_ext = detect_audio_extension(audio_bytes)
                                if cache_manager:
                                    audio_path = cache_manager.save_audio_preview(map_id, audio_bytes)
                                    if audio_path:
                                        audio_ext = Path(audio_path).suffix

                        return MapMetadata(
                            id=map_id,
                            file_path=file_path_str,
                            file_name=path.name,
                            file_size=file_size,
                            mtime=mtime,
                            title=title,
                            artist=artist,
                            mapper=mapper or "Unknown Mapper",
                            difficulty=diff_tier,
                            difficulty_name=diff_display,
                            difficulty_rating=star_rating,
                            bpm=bpm,
                            duration_ms=duration_ms,
                            note_count=note_count,
                            is_quantum=is_quantum,
                            has_audio=has_audio,
                            has_cover=has_cover,
                            audio_ext=audio_ext,
                            cover_path=cover_path,
                            audio_path=audio_path,
                            format=MapFormat.ZIP_ARCHIVE,
                            format_version=1,
                            file_hash=file_hash,
                            content_hash=map_id or file_hash,
                            is_corrupt=False
                        )
                    except Exception:
                        pass

            # Archive valid but no standard map files identified
            artist, title = MapParser._split_artist_and_title(path.stem)
            return MapMetadata(
                id=path.stem,
                file_path=file_path_str,
                file_name=path.name,
                file_size=file_size,
                mtime=mtime,
                title=title,
                artist=artist,
                mapper="Unknown",
                difficulty=DifficultyTier.UNRATED,
                format=MapFormat.ZIP_ARCHIVE,
                file_hash=file_hash,
                is_corrupt=False
            )

        except Exception as e:
            return MapMetadata(
                id=path.stem,
                file_path=file_path_str,
                file_name=path.name,
                file_size=file_size,
                mtime=mtime,
                file_hash=file_hash,
                format=MapFormat.ZIP_ARCHIVE,
                is_corrupt=True,
                error_message=f"ZIP read error: {str(e)}"
            )

    @staticmethod
    def _parse_directory_map(path: Path, cache_manager: Optional[Any] = None) -> MapMetadata:
        """Parses an unzipped beatmap folder."""
        file_path_str = str(path)
        mtime = path.stat().st_mtime
        
        # Calculate folder size
        total_size = sum(f.stat().st_size for f in path.glob("**/*") if f.is_file())
        
        # Look for JSON metadata
        for json_name in ("metadata.json", "meta.json", "map.json", "map"):
            json_path = path / json_name
            if json_path.exists() and json_path.is_file():
                try:
                    with open(json_path, "r", encoding="utf-8", errors="ignore") as f:
                        data = json.load(f)
                    raw_title = data.get("Title") or data.get("title") or data.get("name") or path.name
                    raw_song = data.get("SongName") or data.get("song_name") or ""
                    explicit_artist = data.get("Artist") or data.get("artist")
                    if explicit_artist:
                        artist = str(explicit_artist).strip()
                        title = str(raw_title).strip()
                    else:
                        artist, title = MapParser._split_artist_and_title(raw_title, raw_song)

                    mappers_raw = data.get("Mappers") or data.get("mappers") or data.get("mapper") or data.get("creator") or "Unknown Mapper"
                    mapper = ", ".join(str(x) for x in mappers_raw) if isinstance(mappers_raw, list) else str(mappers_raw)
                    bpm = float(data.get("BPM") or data.get("bpm") or 0.0)
                    diff_val = data.get("Difficulty") if "Difficulty" in data else data.get("difficulty", 0)
                    diff = DifficultyTier.from_value(diff_val)
                    notes = data.get("Notes") or data.get("notes") or []
                    if bpm == 0.0 and notes:
                        bpm = calculate_bpm_from_notes(notes)

                    raw_dur = float(data.get("Duration") or data.get("duration") or data.get("duration_ms") or 0.0)
                    duration_ms = int(raw_dur) if raw_dur > 1000.0 else (int(raw_dur * 1000.0) if raw_dur > 0 else 0)

                    # Resolve actual cover & audio paths on disk
                    cover_path = None
                    for cname in ("cover.png", "cover.jpg", "cover.jpeg", "cover.webp", "cover"):
                        c_file = path / cname
                        if c_file.exists() and c_file.is_file():
                            cover_path = str(c_file)
                            break

                    audio_path = None
                    audio_ext = ""
                    map_id = str(data.get("LegacyId") or data.get("OnlineId") or path.name)
                    audio_candidates = [
                        path / aname for aname in (
                            "audio.mp3", "audio.ogg", "audio.wav", "audio.flac", "audio.m4a", "audio.opus",
                            "song.mp3", "song.ogg", "song.wav", "song.flac", "song.m4a", "song.opus",
                            "audio", "song",
                        )
                    ]
                    for a_file in audio_candidates:
                        if a_file.exists() and a_file.is_file():
                            if not a_file.suffix and cache_manager:
                                with open(a_file, "rb") as af:
                                    audio_bytes = af.read()
                                audio_path = cache_manager.save_audio_preview(map_id, audio_bytes)
                                audio_ext = Path(audio_path).suffix if audio_path else detect_audio_extension(audio_bytes)
                            else:
                                audio_path = str(a_file)
                                audio_ext = a_file.suffix.lower()
                            break
                    if not audio_path:
                        for f in path.iterdir():
                            if f.is_file() and f.suffix.lower() in (".mp3", ".ogg", ".wav", ".flac", ".m4a", ".opus"):
                                audio_path = str(f)
                                audio_ext = f.suffix.lower()
                                break

                    return MapMetadata(
                        id=map_id,
                        file_path=file_path_str,
                        file_name=path.name,
                        file_size=total_size,
                        mtime=mtime,
                        title=title,
                        artist=artist,
                        mapper=mapper,
                        difficulty=diff,
                        difficulty_name=diff.display_name,
                        bpm=bpm,
                        duration_ms=duration_ms,
                        note_count=len(notes),
                        has_cover=cover_path is not None,
                        has_audio=audio_path is not None,
                        audio_ext=audio_ext,
                        cover_path=cover_path,
                        audio_path=audio_path,
                        format=MapFormat.DIRECTORY,
                        file_hash=path.name,
                        content_hash=path.name,
                        is_corrupt=False
                    )
                except Exception:
                    pass

        # Check if an .sspm is inside the folder
        sspm_files = list(path.glob("*.sspm"))
        if sspm_files:
            meta = MapParser._parse_sspm(sspm_files[0], cache_manager)
            meta.file_path = file_path_str
            meta.file_name = path.name
            meta.file_size = total_size
            meta.format = MapFormat.DIRECTORY
            return meta

        artist, title = MapParser._split_artist_and_title(path.name)
        return MapMetadata(
            id=path.name,
            file_path=file_path_str,
            file_name=path.name,
            file_size=total_size,
            mtime=mtime,
            title=title,
            artist=artist,
            mapper="Unknown",
            difficulty=DifficultyTier.UNRATED,
            format=MapFormat.DIRECTORY,
            file_hash=path.name,
            is_corrupt=False
        )

    @staticmethod
    def _parse_text_chart(path: Path) -> MapMetadata:
        """Parses legacy Sound Space txt note format."""
        file_path_str = str(path)
        file_size = path.stat().st_size
        mtime = path.stat().st_mtime
        file_hash = calculate_file_hash(file_path_str)

        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read().strip()

            # Format: offset,x|y|time,x|y|time...
            parts = content.split(",")
            notes = []
            if len(parts) > 1:
                for p in parts[1:]:
                    sub = p.split("|")
                    if len(sub) == 3:
                        try:
                            x = float(sub[0])
                            y = float(sub[1])
                            ms = int(sub[2])
                            notes.append((x, y, ms))
                        except ValueError:
                            pass

            artist, title = MapParser._split_artist_and_title(path.stem)
            bpm = calculate_bpm_from_notes(notes) if notes else 0.0
            duration_ms = notes[-1][2] if notes else 0

            return MapMetadata(
                id=path.stem,
                file_path=file_path_str,
                file_name=path.name,
                file_size=file_size,
                mtime=mtime,
                title=title,
                artist=artist,
                mapper="Unknown",
                difficulty=DifficultyTier.UNRATED,
                difficulty_name="Legacy Text",
                bpm=bpm,
                duration_ms=duration_ms,
                note_count=len(notes),
                format=MapFormat.UNKNOWN,
                file_hash=file_hash,
                content_hash=file_hash,
                is_corrupt=False
            )
        except Exception as e:
            return MapMetadata(
                id=path.stem,
                file_path=file_path_str,
                file_name=path.name,
                file_size=file_size,
                mtime=mtime,
                file_hash=file_hash,
                is_corrupt=True,
                error_message=f"Text chart parse error: {str(e)}"
            )

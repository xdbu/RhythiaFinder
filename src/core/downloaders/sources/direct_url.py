"""
RhythiaFinder - Direct URL & Import Adapter
Handles direct URL downloads (Discord CDN, Google Drive, direct HTTP links) and file imports.
"""

from __future__ import annotations

import os
import re
import ssl
import urllib.parse
import urllib.request
from typing import Optional, Tuple

from src.core.downloaders.models import RemoteBeatmap
from src.core.models import DifficultyTier


class DirectUrlAdapter:
    @staticmethod
    def resolve_url_beatmap(url: str, custom_name: str = "") -> RemoteBeatmap:
        """
        Inspects an arbitrary URL via HTTP HEAD or URL structure to create a RemoteBeatmap.
        """
        clean_url = url.strip()
        parsed = urllib.parse.urlparse(clean_url)
        path = parsed.path
        filename = urllib.parse.unquote(os.path.basename(path))
        
        # If url has query params or special cdn formatting (e.g. Discord)
        if not filename or "." not in filename:
            filename = custom_name or "imported_beatmap.sspm"

        title = filename
        for ext in (".sspm", ".rhm", ".zip", ".osz"):
            if title.lower().endswith(ext):
                title = title[:-len(ext)]
                break

        artist = "Direct URL"
        if " - " in title:
            parts = title.split(" - ", 1)
            artist = parts[0].strip()
            title = parts[1].strip()

        # Query HEAD to check file size if possible
        file_size = 0
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            req = urllib.request.Request(
                clean_url,
                method="HEAD",
                headers={"User-Agent": "RhythiaFinder/1.0"}
            )
            with urllib.request.urlopen(req, timeout=4, context=ctx) as resp:
                cl = resp.headers.get("Content-Length")
                if cl:
                    file_size = int(cl)
                cd = resp.headers.get("Content-Disposition")
                if cd and "filename=" in cd:
                    match = re.search(r'filename=["\']?([^"\';]+)["\']?', cd)
                    if match:
                        disp_name = match.group(1)
                        if " - " in disp_name:
                            p = disp_name.split(" - ", 1)
                            artist = p[0].strip()
                            title = p[1].strip()
                        else:
                            title = disp_name
        except Exception:
            pass

        format_hint = "rhm" if filename.lower().endswith(".rhm") else "sspm"
        url_hash = hex(abs(hash(clean_url)))[2:10]

        return RemoteBeatmap(
            id=f"url_{url_hash}",
            title=title,
            artist=artist,
            mapper="External Source",
            difficulty=DifficultyTier.UNRATED,
            difficulty_name="Unrated",
            bpm=0.0,
            note_count=0,
            duration_ms=0,
            is_quantum=False,
            file_size=file_size or 3500000,
            download_url=clean_url,
            cover_url="",
            source="Direct URL",
            download_count=1,
            rating=5.0,
            tags=["import", "url"],
            format_hint=format_hint
        )

"""
RhythiaFinder - Rhythia.com Source Adapters
Connects live to the official Rhythia production API (13,900+ beatmaps) with full server-side
text search, sorting, status filtering (Ranked/Approved/Newest/Popular), and genuine .rhm downloads.
"""

from __future__ import annotations

import json
import ssl
import time
import urllib.request
from typing import List, Optional, Dict, Any, Tuple

from src.core.downloaders.base import BaseSourceAdapter
from src.core.downloaders.models import RemoteBeatmap, SourceStatus
from src.core.models import DifficultyTier


class RhythiaComAdapter(BaseSourceAdapter):
    API_ENDPOINT = "https://production.rhythia.com/api/getBeatmaps"
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) RhythiaFinder/1.0"

    def __init__(self, channel_name: str = "rhythia_com", channel_display: str = "Rhythia.com",
                 default_sort: str = "newest", default_status: Optional[str] = None,
                 enabled_default: bool = True):
        self._channel_name = channel_name
        self._channel_display = channel_display
        self._default_sort = default_sort
        self._default_status = default_status
        self._enabled_default = enabled_default

        self._ctx = ssl.create_default_context()
        self._ctx.check_hostname = False
        self._ctx.verify_mode = ssl.CERT_NONE
        self._cache: Dict[Tuple[Any, ...], Tuple[float, List[RemoteBeatmap]]] = {}
        self._total_remote: int = 0

    @property
    def name(self) -> str:
        return self._channel_name

    @property
    def display_name(self) -> str:
        return self._channel_display

    @property
    def is_enabled_by_default(self) -> bool:
        return self._enabled_default

    def _query_api(
        self,
        query: str = "",
        page: int = 1,
        sort: Optional[str] = None,
        status: Optional[str] = None
    ) -> List[RemoteBeatmap]:
        payload: Dict[str, Any] = {
            "page": max(1, int(page)),
            "session": "",
            "sort": sort or self._default_sort,
        }
        q = query.strip()
        if q:
            payload["textFilter"] = q
        st = status or self._default_status
        if st:
            payload["status"] = st

        cache_key = (payload["page"], payload.get("sort"), payload.get("textFilter", ""), payload.get("status", ""))
        now = time.time()
        cached = self._cache.get(cache_key)
        if cached and (now - cached[0] < 120):
            return list(cached[1])

        req = urllib.request.Request(
            self.API_ENDPOINT,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "User-Agent": self.USER_AGENT,
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=10, context=self._ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self._total_remote = int(data.get("total") or self._total_remote)
                beatmaps = data.get("beatmaps", []) or []
                results: List[RemoteBeatmap] = []
                for b in beatmaps:
                    rb = self._map_to_remote(b)
                    if rb:
                        results.append(rb)
                self._cache[cache_key] = (now, results)
                return list(results)
        except Exception:
            return []

    def _map_to_remote(self, b: Dict[str, Any]) -> Optional[RemoteBeatmap]:
        dl_url = b.get("beatmapFile")
        if not dl_url or not isinstance(dl_url, str):
            return None

        raw_title = str(b.get("title") or "Unknown Title").strip()
        artist = b.get("artist")
        title = raw_title
        if not artist and " - " in raw_title:
            parts = raw_title.split(" - ", 1)
            artist = parts[0].strip() or "Unknown Artist"
            title = parts[1].strip() or raw_title
        elif not artist:
            artist = "Unknown Artist"

        mapper = str(b.get("ownerUsername") or b.get("owner") or "Community Mapper")
        diff_val = b.get("difficulty", 0)
        diff_tier = DifficultyTier.from_value(diff_val)

        # NOTE: production.rhythia.com 'length' field is ALREADY in milliseconds!
        raw_len = float(b.get("length") or 0.0)
        duration_ms = int(raw_len) if raw_len > 1000.0 else (int(raw_len * 1000.0) if raw_len > 0 else 0)

        raw_cover = b.get("previewImage") or b.get("image") or ""
        cover = ""
        if isinstance(raw_cover, dict):
            cover = raw_cover.get("medium") or raw_cover.get("small") or raw_cover.get("large") or ""
        elif isinstance(raw_cover, str):
            cover = raw_cover

        raw_tags = b.get("tags") or ""
        if isinstance(raw_tags, str):
            tags = [t.strip().lower() for t in raw_tags.split(",") if t.strip()]
        elif isinstance(raw_tags, list):
            tags = [str(t).strip().lower() for t in raw_tags if str(t).strip()]
        else:
            tags = []

        status_label = str(b.get("status") or "").upper()
        if status_label == "RANKED":
            tags.append("ranked")
        elif status_label == "APPROVED":
            tags.append("approved")
        elif status_label == "QUALIFIED":
            tags.append("qualified")

        if b.get("ranked") or status_label in ("RANKED", "APPROVED"):
            tags.append("featured")

        star_rating = float(b.get("starRating") or 0.0)
        format_hint = "rhm" if dl_url.lower().endswith(".rhm") else ("zip" if dl_url.lower().endswith(".zip") else "sspm")

        return RemoteBeatmap(
            id=f"{self._channel_name}_{b.get('id', '')}",
            title=title,
            artist=artist,
            mapper=mapper,
            difficulty=diff_tier,
            difficulty_name=diff_tier.display_name,
            bpm=0.0,
            note_count=0,
            duration_ms=duration_ms,
            is_quantum=("quantum" in tags or "quantum" in raw_title.lower()),
            file_size=int(b.get("fileSize") or 0),
            download_url=dl_url,
            cover_url=cover,
            source=self._channel_display,
            download_count=int(b.get("playcount") or 0),
            rating=5.0,
            star_rating=star_rating,
            status_label=status_label,
            tags=tags,
            format_hint=format_hint,
        )

    def search(
        self,
        query: str = "",
        difficulty: Optional[DifficultyTier] = None,
        page: int = 1,
        limit: int = 50,
        sort: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[RemoteBeatmap]:
        results = self._query_api(query=query, page=page, sort=sort, status=status)
        if difficulty is not None:
            results = [m for m in results if m.difficulty == difficulty]
        return results[:limit]

    def get_recent(self, page: int = 1, limit: int = 50) -> List[RemoteBeatmap]:
        return self.search(page=page, limit=limit, sort="newest")

    def get_popular(self, page: int = 1, limit: int = 50) -> List[RemoteBeatmap]:
        return self.search(page=page, limit=limit, sort="playCount")

    def health_check(self) -> SourceStatus:
        start = time.time()
        try:
            payload: Dict[str, Any] = {"page": 1, "session": "", "sort": self._default_sort}
            if self._default_status:
                payload["status"] = self._default_status
            req = urllib.request.Request(
                self.API_ENDPOINT,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": self.USER_AGENT}
            )
            with urllib.request.urlopen(req, timeout=5, context=self._ctx) as resp:
                elapsed = (time.time() - start) * 1000.0
                data = json.loads(resp.read().decode("utf-8"))
                total = int(data.get("total") or self._total_remote)
                self._total_remote = total
                return SourceStatus(
                    name=self.name,
                    display_name=self.display_name,
                    is_available=True,
                    latency_ms=elapsed,
                    map_count=total,
                )
        except Exception as e:
            elapsed = (time.time() - start) * 1000.0
            return SourceStatus(
                name=self.name,
                display_name=self.display_name,
                is_available=False,
                latency_ms=elapsed,
                error_message=str(e),
            )

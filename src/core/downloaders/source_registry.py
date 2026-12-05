"""
RhythiaFinder - Source Registry
Aggregates, manages, and health-monitors live community beatmap channels.
"""

from __future__ import annotations

from typing import List, Dict, Optional
from concurrent.futures import ThreadPoolExecutor

from src.core.downloaders.base import BaseSourceAdapter
from src.core.downloaders.models import RemoteBeatmap, SourceStatus
from src.core.downloaders.sources.rhythia_com import RhythiaComAdapter
from src.core.downloaders.sources.rhythia_db import RhythiaDBAdapter
from src.core.downloaders.sources.rhythians import RhythiansAdapter
from src.core.models import DifficultyTier


class SourceRegistry:
    def __init__(self):
        self._sources: Dict[str, BaseSourceAdapter] = {}
        self._enabled_sources: Dict[str, bool] = {}
        self._register_defaults()

    def _register_defaults(self):
        self.register_source(RhythiaComAdapter())
        self.register_source(RhythiaDBAdapter())
        self.register_source(RhythiansAdapter())

    def register_source(self, adapter: BaseSourceAdapter):
        self._sources[adapter.name] = adapter
        if adapter.name not in self._enabled_sources:
            self._enabled_sources[adapter.name] = adapter.is_enabled_by_default

    def set_source_enabled(self, name: str, enabled: bool):
        if name in self._sources:
            self._enabled_sources[name] = enabled

    def is_source_enabled(self, name: str) -> bool:
        return self._enabled_sources.get(name, True)

    def get_sources(self) -> List[BaseSourceAdapter]:
        return list(self._sources.values())

    def get_source(self, name: str) -> Optional[BaseSourceAdapter]:
        return self._sources.get(name)

    def search_all(
        self,
        query: str = "",
        difficulty: Optional[DifficultyTier] = None,
        page: int = 1,
        limit_per_source: int = 40,
        source_filter: Optional[str] = None,
        sort: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[RemoteBeatmap]:
        """
        Queries enabled live channels in parallel, merges, and deduplicates by download_url & normalized title.
        """
        if source_filter and source_filter in self._sources:
            target_sources = [self._sources[source_filter]]
        else:
            target_sources = [src for name, src in self._sources.items() if self._enabled_sources.get(name, True)]

        if not target_sources:
            return []

        def _run_src(src: BaseSourceAdapter):
            if isinstance(src, RhythiaComAdapter):
                return src.search(query=query, difficulty=difficulty, page=page, limit=limit_per_source, sort=sort, status=status)
            return src.search(query=query, difficulty=difficulty, page=page, limit=limit_per_source)

        all_results: List[RemoteBeatmap] = []
        with ThreadPoolExecutor(max_workers=min(len(target_sources), 4)) as executor:
            futures = [executor.submit(_run_src, src) for src in target_sources]
            for fut in futures:
                try:
                    all_results.extend(fut.result())
                except Exception:
                    pass

        # Deduplicate cleanly by download_url / (title, artist)
        seen_urls = set()
        seen_titles = set()
        deduped: List[RemoteBeatmap] = []
        for m in all_results:
            key = (m.title.strip().lower(), m.artist.strip().lower())
            if m.download_url not in seen_urls and key not in seen_titles:
                seen_urls.add(m.download_url)
                seen_titles.add(key)
                deduped.append(m)

        return deduped

    def health_check_all(self) -> Dict[str, SourceStatus]:
        statuses = {}
        with ThreadPoolExecutor(max_workers=min(len(self._sources), 4)) as executor:
            futures = {
                name: executor.submit(src.health_check)
                for name, src in self._sources.items()
            }
            for name, fut in futures.items():
                try:
                    statuses[name] = fut.result()
                except Exception as e:
                    statuses[name] = SourceStatus(
                        name=name,
                        display_name=self._sources[name].display_name,
                        is_available=False,
                        error_message=str(e),
                    )
        return statuses

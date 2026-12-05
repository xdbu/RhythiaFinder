"""
RhythiaFinder - Rhythia Popular Hits Adapter
Queries highest-playcount beatmaps live from production.rhythia.com (zero dead links).
"""

from __future__ import annotations

from src.core.downloaders.sources.rhythia_com import RhythiaComAdapter


class RhythiansAdapter(RhythiaComAdapter):
    """Live Top Played beatmaps feed backed by production.rhythia.com."""

    def __init__(self):
        super().__init__(
            channel_name="rhythia_popular",
            channel_display="Most Played",
            default_sort="playCount",
            default_status=None,
            enabled_default=True,
        )

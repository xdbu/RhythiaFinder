"""
RhythiaFinder - Rhythia Ranked Channel Adapter
Queries verified RANKED beatmaps live from production.rhythia.com (zero dead mirrors).
"""

from __future__ import annotations

from src.core.downloaders.sources.rhythia_com import RhythiaComAdapter


class RhythiaDBAdapter(RhythiaComAdapter):
    """Live Ranked beatmaps feed backed by production.rhythia.com."""

    def __init__(self):
        super().__init__(
            channel_name="rhythia_ranked",
            channel_display="Rhythia Ranked",
            default_sort="newest",
            default_status="RANKED",
            enabled_default=True,
        )

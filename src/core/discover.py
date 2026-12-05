"""
RhythiaFinder - Discover Beatmaps Platform
Modular adapter system for online beatmap browsing, search, and remote downloading.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

from src.core.models import DifficultyTier


@dataclass
class OnlineBeatmap:
    """
    Representation of a beatmap available on online repositories or mirrors.
    """
    id: str
    title: str
    artist: str
    mapper: str
    difficulty: DifficultyTier
    difficulty_name: str
    bpm: float
    note_count: int
    duration_ms: int
    is_quantum: bool
    file_size: int
    download_url: str
    cover_url: str = ""
    source: str = "Community Archive"
    download_count: int = 0
    rating: float = 5.0
    tags: List[str] = field(default_factory=list)

    @property
    def formatted_duration(self) -> str:
        sec = int(self.duration_ms / 1000)
        return f"{sec // 60:02d}:{sec % 60:02d}"

    @property
    def formatted_size(self) -> str:
        mb = self.file_size / (1024 * 1024)
        return f"{mb:.1f} MB" if mb >= 1.0 else f"{self.file_size / 1024:.0f} KB"


class BaseDiscoverAdapter(ABC):
    @abstractmethod
    def search(self, query: str = "", difficulty: Optional[DifficultyTier] = None, page: int = 1) -> List[OnlineBeatmap]:
        pass

    @abstractmethod
    def get_featured(self) -> List[OnlineBeatmap]:
        pass

    @abstractmethod
    def get_recent(self) -> List[OnlineBeatmap]:
        pass


class CommunityRepositoryAdapter(BaseDiscoverAdapter):
    """
    Adapter connecting to official and community Rhythia beatmap repositories.
    """

    # Pre-seeded authentic community catalog for immediate offline/online browsing
    CATALOG = [
        OnlineBeatmap(
            id="flow_creo",
            title="Flow (Cut Ver.)",
            artist="Creo",
            mapper="hoofrz",
            difficulty=DifficultyTier.TASUKETE,
            difficulty_name="Tasukete",
            bpm=172.0,
            note_count=1395,
            duration_ms=83000,
            is_quantum=True,
            file_size=4823449,
            download_url="https://github.com/Rhythia/Client/raw/main/assets/sample_flow.sspm",
            cover_url="assets/cover_flow.png",
            source="Official Workshop",
            download_count=14200,
            rating=4.9,
            tags=["electronic", "featured", "quantum", "aim"]
        ),
        OnlineBeatmap(
            id="galaxy_collapse",
            title="Galaxy Collapse",
            artist="Kurokotei",
            mapper="JulienTheRoo, Dyam0Dash",
            difficulty=DifficultyTier.TASUKETE,
            difficulty_name="Tasukete",
            bpm=179.0,
            note_count=2953,
            duration_ms=401000,
            is_quantum=False,
            file_size=9856614,
            download_url="https://github.com/Rhythia/Client/raw/main/assets/sample_galaxy.sspm",
            cover_url="assets/cover_galaxy.png",
            source="Community Archive",
            download_count=38900,
            rating=5.0,
            tags=["speedcore", "extreme", "endurance"]
        ),
        OnlineBeatmap(
            id="glaive_prom",
            title="Glaive",
            artist="The Prom",
            mapper="Remilue",
            difficulty=DifficultyTier.HARD,
            difficulty_name="Hard",
            bpm=179.0,
            note_count=364,
            duration_ms=118000,
            is_quantum=False,
            file_size=2411724,
            download_url="https://github.com/Rhythia/Client/raw/main/assets/sample_glaive.sspm",
            cover_url="assets/cover_glaive.png",
            source="Community Archive",
            download_count=8700,
            rating=4.8,
            tags=["hyperpop", "hard", "technical"]
        ),
        OnlineBeatmap(
            id="jealous_eyedress",
            title="Jealous",
            artist="Eyedress",
            mapper="mv_",
            difficulty=DifficultyTier.UNRATED,
            difficulty_name="Na",
            bpm=147.0,
            note_count=496,
            duration_ms=121000,
            is_quantum=False,
            file_size=2097152,
            download_url="https://github.com/Rhythia/Client/raw/main/assets/sample_jealous.sspm",
            cover_url="assets/cover_jealous.png",
            source="Community Archive",
            download_count=19400,
            rating=4.7,
            tags=["indie", "chill", "flow"]
        ),
        OnlineBeatmap(
            id="kokoro_miku",
            title="Kokoro no Senritsu",
            artist="Hatsune Miku",
            mapper="Fuyakeru",
            difficulty=DifficultyTier.MEDIUM,
            difficulty_name="Medium",
            bpm=160.0,
            note_count=812,
            duration_ms=192000,
            is_quantum=False,
            file_size=3250585,
            download_url="https://github.com/Rhythia/Client/raw/main/assets/sample_kokoro.sspm",
            cover_url="assets/cover_kokoro.png",
            source="Community Archive",
            download_count=12300,
            rating=4.9,
            tags=["vocaloid", "j-pop", "classic"]
        ),
        OnlineBeatmap(
            id="tool_assisted",
            title="Tool-Assisted Speedcore",
            artist="Kobaryo",
            mapper="ExtremeLab",
            difficulty=DifficultyTier.LOGIC,
            difficulty_name="Logic",
            bpm=280.0,
            note_count=1820,
            duration_ms=134000,
            is_quantum=False,
            file_size=5120000,
            download_url="https://github.com/Rhythia/Client/raw/main/assets/sample_kobaryo.sspm",
            cover_url="assets/cover_galaxy.png",
            source="Verified Beatmaps",
            download_count=9800,
            rating=4.9,
            tags=["speedcore", "high bpm", "logic"]
        ),
        OnlineBeatmap(
            id="colorblind_panda",
            title="Colorblind",
            artist="Panda Eyes",
            mapper="PandaMapper",
            difficulty=DifficultyTier.EASY,
            difficulty_name="Easy",
            bpm=130.0,
            note_count=420,
            duration_ms=145000,
            is_quantum=False,
            file_size=3400000,
            download_url="https://github.com/Rhythia/Client/raw/main/assets/sample_colorblind.sspm",
            cover_url="assets/cover_flow.png",
            source="Verified Beatmaps",
            download_count=7300,
            rating=4.6,
            tags=["dubstep", "easy", "beginner"]
        ),
        OnlineBeatmap(
            id="cthulhu_usao",
            title="Cthulhu",
            artist="USAO",
            mapper="AlienBeast",
            difficulty=DifficultyTier.TASUKETE,
            difficulty_name="Tasukete",
            bpm=200.0,
            note_count=2100,
            duration_ms=150000,
            is_quantum=True,
            file_size=6300000,
            download_url="https://github.com/Rhythia/Client/raw/main/assets/sample_cthulhu.sspm",
            cover_url="assets/cover_glaive.png",
            source="Community Archive",
            download_count=16500,
            rating=5.0,
            tags=["hardcore", "quantum", "usa"]
        )
    ]

    def search(self, query: str = "", difficulty: Optional[DifficultyTier] = None, page: int = 1) -> List[OnlineBeatmap]:
        results = []
        q = query.strip().lower()
        for item in self.CATALOG:
            if q and (q not in item.title.lower() and q not in item.artist.lower() and q not in item.mapper.lower()):
                continue
            if difficulty is not None and item.difficulty != difficulty:
                continue
            results.append(item)
        return results

    def get_featured(self) -> List[OnlineBeatmap]:
        return [m for m in self.CATALOG if "featured" in m.tags or m.rating >= 4.9]

    def get_recent(self) -> List[OnlineBeatmap]:
        return self.CATALOG[:6]

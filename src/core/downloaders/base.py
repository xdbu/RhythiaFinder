"""
RhythiaFinder - Base Community Source Adapter
Abstract interface for beatmap discovery repositories and mirrors.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional

from src.core.downloaders.models import RemoteBeatmap, SourceStatus
from src.core.models import DifficultyTier


class BaseSourceAdapter(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Machine identifier (e.g. 'rhythia_com', 'rhythia_db', 'rhythians')."""
        pass

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable display name."""
        pass

    @property
    @abstractmethod
    def is_enabled_by_default(self) -> bool:
        pass

    @abstractmethod
    def search(
        self,
        query: str = "",
        difficulty: Optional[DifficultyTier] = None,
        page: int = 1,
        limit: int = 50
    ) -> List[RemoteBeatmap]:
        pass

    @abstractmethod
    def get_recent(self, page: int = 1, limit: int = 50) -> List[RemoteBeatmap]:
        pass

    @abstractmethod
    def get_popular(self, page: int = 1, limit: int = 50) -> List[RemoteBeatmap]:
        pass

    @abstractmethod
    def health_check(self) -> SourceStatus:
        """Performs a lightweight ping/check to report status and latency."""
        pass

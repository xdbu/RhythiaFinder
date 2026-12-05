"""
RhythiaFinder - Beatmap Download & Installation Subsystem
"""

from src.core.downloaders.models import (
    DownloadStatus,
    RemoteBeatmap,
    DownloadTask,
    SourceStatus
)
from src.core.downloaders.archive_handler import ArchiveHandler
from src.core.downloaders.validator import BeatmapValidator
from src.core.downloaders.base import BaseSourceAdapter
from src.core.downloaders.sources.rhythia_com import RhythiaComAdapter
from src.core.downloaders.sources.rhythia_db import RhythiaDBAdapter
from src.core.downloaders.sources.rhythians import RhythiansAdapter
from src.core.downloaders.sources.direct_url import DirectUrlAdapter
from src.core.downloaders.source_registry import SourceRegistry
from src.core.downloaders.installer import BeatmapInstaller, DuplicatePolicy, InstallResult
from src.core.downloaders.download_manager import DownloadManager

__all__ = [
    "DownloadStatus",
    "RemoteBeatmap",
    "DownloadTask",
    "SourceStatus",
    "ArchiveHandler",
    "BeatmapValidator",
    "BaseSourceAdapter",
    "RhythiaComAdapter",
    "RhythiaDBAdapter",
    "RhythiansAdapter",
    "DirectUrlAdapter",
    "SourceRegistry",
    "BeatmapInstaller",
    "DuplicatePolicy",
    "InstallResult",
    "DownloadManager",
]

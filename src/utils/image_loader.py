"""
RhythiaFinder - Asynchronous Remote Cover Image Loader
Downloads, caches on disk (.cache/remote_covers), and delivers QPixmap thumbnails to UI cards safely.
"""

from __future__ import annotations

import hashlib
import os
import ssl
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, Optional

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QPixmap
from src.utils.paths import get_app_base_dir, get_cache_dir


class AsyncImageLoader(QObject):
    """Thread-safe asynchronous HTTP(S) image fetcher with memory & disk caching."""
    image_loaded = Signal(str, str)  # url, local_cache_path

    _instance: Optional[AsyncImageLoader] = None

    @classmethod
    def instance(cls) -> AsyncImageLoader:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, cache_dir: Optional[str] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.cache_dir = Path(cache_dir) if cache_dir else (get_cache_dir() / "remote_covers")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._mem_cache: Dict[str, QPixmap] = {}
        self._pending: set[str] = set()
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="ImgLoader")
        self._ctx = ssl.create_default_context()
        self._ctx.check_hostname = False
        self._ctx.verify_mode = ssl.CERT_NONE

    def _cache_path_for(self, url: str) -> Path:
        digest = hashlib.sha1(url.encode("utf-8", errors="ignore")).hexdigest()[:24]
        ext = ".webp" if ".webp" in url.lower() else (".png" if ".png" in url.lower() else ".jpg")
        return self.cache_dir / f"{digest}{ext}"

    def get_pixmap_sync(self, url_or_path: str, size: int = 64) -> Optional[QPixmap]:
        if not url_or_path or not isinstance(url_or_path, str):
            return None

        # Local path check
        if not (url_or_path.startswith("http://") or url_or_path.startswith("https://")):
            local = url_or_path if os.path.isabs(url_or_path) else os.path.join(str(get_app_base_dir()), url_or_path)
            if os.path.exists(local):
                pix = QPixmap(local)
                if not pix.isNull():
                    return pix.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            return None

        # Memory / Disk cache hit
        if url_or_path in self._mem_cache:
            return self._mem_cache[url_or_path].scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)

        disk_path = self._cache_path_for(url_or_path)
        if disk_path.exists() and disk_path.stat().st_size > 32:
            pix = QPixmap(str(disk_path))
            if not pix.isNull():
                self._mem_cache[url_or_path] = pix
                return pix.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)

        # Schedule background fetch if not already in flight
        self.request(url_or_path)
        return None

    def request(self, url: str) -> None:
        if not url or not (url.startswith("http://") or url.startswith("https://")):
            return
        disk_path = self._cache_path_for(url)
        if disk_path.exists() and disk_path.stat().st_size > 32:
            self.image_loaded.emit(url, str(disk_path))
            return
        if url in self._pending:
            return
        self._pending.add(url)
        self._executor.submit(self._download_worker, url, disk_path)

    def _download_worker(self, url: str, dest_path: Path) -> None:
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) RhythiaFinder/1.0"}
            )
            with urllib.request.urlopen(req, timeout=8, context=self._ctx) as resp:
                data = resp.read()
                if data and len(data) > 32:
                    tmp = dest_path.with_suffix(".tmp")
                    with open(tmp, "wb") as f:
                        f.write(data)
                    os.replace(tmp, dest_path)
                    self.image_loaded.emit(url, str(dest_path))
        except Exception:
            pass
        finally:
            self._pending.discard(url)

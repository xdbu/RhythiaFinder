"""
RhythiaFinder - Multi-threaded Asynchronous Download Manager
Manages real-time network downloads with HTTP Range pause/resume, speed throttling,
queue persistence, safe cancellation, and auto-installation pipeline.
"""

from __future__ import annotations

import json
import os
import ssl
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, QThread, Signal

from src.core.downloaders.installer import BeatmapInstaller, DuplicatePolicy
from src.core.downloaders.models import DownloadStatus, DownloadTask, RemoteBeatmap
from src.core.downloaders.sources.direct_url import DirectUrlAdapter
from src.utils.cache import MetadataCache


class DownloadWorker(QThread):
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) RhythiaFinder/1.0"

    progress = Signal(str, int, int, float)  # task_id, downloaded, total, speed_bps
    completed = Signal(str, str)             # task_id, temp_path
    paused = Signal(str, int)                # task_id, downloaded_so_far
    failed = Signal(str, str)                # task_id, error_message

    def __init__(self, task: DownloadTask, temp_dir: Path, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.task = task
        self.temp_dir = temp_dir
        self._is_cancelled = False
        self._is_paused = False
        self._ctx = ssl.create_default_context()
        self._ctx.check_hostname = False
        self._ctx.verify_mode = ssl.CERT_NONE

    def cancel(self):
        self._is_cancelled = True

    def pause(self):
        self._is_paused = True

    def run(self):
        dest_filename = f"{self.task.id}.part"
        dest_path = self.temp_dir / dest_filename
        self.task.temp_file = str(dest_path)

        # Local file path support (drag-drop/test)
        if os.path.exists(self.task.url):
            try:
                file_size = os.path.getsize(self.task.url)
                self.task.total_bytes = file_size
                transferred = dest_path.stat().st_size if (dest_path.exists() and self.task.downloaded_bytes > 0) else 0
                if transferred > file_size:
                    transferred = 0
                mode = "ab" if transferred > 0 else "wb"
                chunk_size = 65536
                start_time = time.time()
                bytes_this_run = 0

                with open(self.task.url, "rb") as src, open(dest_path, mode) as dst:
                    if transferred > 0:
                        src.seek(transferred)
                    while chunk := src.read(chunk_size):
                        if self._is_cancelled:
                            return
                        if self._is_paused:
                            self.paused.emit(self.task.id, transferred)
                            return
                        dst.write(chunk)
                        transferred += len(chunk)
                        bytes_this_run += len(chunk)
                        elapsed = time.time() - start_time
                        speed = (bytes_this_run / elapsed) if elapsed > 0 else 2.0 * 1024 * 1024
                        self.progress.emit(self.task.id, transferred, file_size, speed)
                        time.sleep(0.015)

                if self._is_cancelled:
                    return
                if self._is_paused:
                    self.paused.emit(self.task.id, transferred)
                    return

                self.completed.emit(self.task.id, str(dest_path))
                return
            except Exception as e:
                if not self._is_cancelled and not self._is_paused:
                    self.failed.emit(self.task.id, str(e))
                return

        # Real HTTP network download with optional HTTP Range resume
        try:
            existing_bytes = dest_path.stat().st_size if dest_path.exists() else 0
            headers = {
                "User-Agent": self.USER_AGENT,
                "Accept": "*/*",
            }
            if existing_bytes > 0 and self.task.total_bytes > existing_bytes:
                headers["Range"] = f"bytes={existing_bytes}-"

            req = urllib.request.Request(self.task.url, headers=headers)
            with urllib.request.urlopen(req, timeout=25, context=self._ctx) as resp:
                status_code = getattr(resp, "status", 200)
                is_partial = (status_code == 206 and existing_bytes > 0)

                content_len = int(resp.headers.get("Content-Length", 0) or 0)
                if is_partial:
                    total_size = existing_bytes + content_len
                    transferred = existing_bytes
                    file_mode = "ab"
                else:
                    total_size = content_len or self.task.total_bytes
                    transferred = 0
                    file_mode = "wb"

                if total_size > 0:
                    self.task.total_bytes = total_size

                last_time = time.time()
                last_transferred = transferred

                with open(dest_path, file_mode) as dst:
                    while True:
                        if self._is_cancelled:
                            return
                        if self._is_paused:
                            self.paused.emit(self.task.id, transferred)
                            return

                        chunk = resp.read(32768)
                        if not chunk:
                            break
                        dst.write(chunk)
                        transferred += len(chunk)

                        now = time.time()
                        if now - last_time >= 0.18:
                            delta_bytes = transferred - last_transferred
                            delta_time = now - last_time
                            speed = (delta_bytes / delta_time) if delta_time > 0 else 0.0
                            self.progress.emit(self.task.id, transferred, total_size, speed)
                            last_time = now
                            last_transferred = transferred

            if self._is_cancelled:
                return
            if self._is_paused:
                self.paused.emit(self.task.id, transferred)
                return

            self.progress.emit(self.task.id, transferred, total_size or transferred, 0.0)
            self.completed.emit(self.task.id, str(dest_path))

        except Exception as e:
            if not self._is_cancelled and not self._is_paused:
                self.failed.emit(self.task.id, str(e))


class DownloadManager(QObject):
    task_added = Signal(object)             # DownloadTask
    task_updated = Signal(object)           # DownloadTask
    task_completed = Signal(object)         # DownloadTask
    task_installed = Signal(object, object) # DownloadTask, MapMetadata
    task_failed = Signal(object, str)       # DownloadTask, error
    task_cancelled = Signal(object)         # DownloadTask
    queue_changed = Signal()

    def __init__(
        self,
        target_install_dir: str,
        cache: Optional[MetadataCache] = None,
        max_concurrent: int = 3,
        auto_install: bool = True,
        duplicate_policy: DuplicatePolicy = DuplicatePolicy.RENAME,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.target_dir = Path(target_install_dir)
        self.cache = cache or MetadataCache()
        self.installer = BeatmapInstaller(str(self.target_dir), self.cache, duplicate_policy=duplicate_policy)
        self.max_concurrent = max(1, int(max_concurrent))
        self.auto_install = auto_install

        self.temp_dir = self.cache.cache_dir / "downloads"
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.queue_file = self.cache.cache_dir / "downloads_queue.json"

        self._tasks: Dict[str, DownloadTask] = {}
        self._active_workers: Dict[str, DownloadWorker] = {}
        self._load_queue()

    def set_target_directory(self, path: str):
        self.target_dir = Path(path)
        self.target_dir.mkdir(parents=True, exist_ok=True)
        self.installer.set_target_directory(str(self.target_dir))

    def set_duplicate_policy(self, policy: DuplicatePolicy):
        self.installer.duplicate_policy = policy

    def set_max_concurrent(self, count: int):
        self.max_concurrent = max(1, int(count))
        self._process_queue()

    def set_auto_install(self, enabled: bool):
        self.auto_install = enabled

    def _load_queue(self):
        if self.queue_file.exists():
            try:
                with open(self.queue_file, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                    for item in raw:
                        t = DownloadTask.from_dict(item)
                        if t.status in (DownloadStatus.DOWNLOADING, DownloadStatus.EXTRACTING, DownloadStatus.INSTALLING):
                            t.status = DownloadStatus.PAUSED
                        self._tasks[t.id] = t
            except Exception:
                pass

    def _save_queue(self):
        try:
            tmp = self.queue_file.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump([t.to_dict() for t in self._tasks.values()], f, indent=2)
            os.replace(tmp, self.queue_file)
        except Exception:
            pass

    def add_download(self, remote_map: RemoteBeatmap) -> DownloadTask:
        for t in self._tasks.values():
            if t.remote_map.download_url == remote_map.download_url and t.status in (
                DownloadStatus.DOWNLOADING, DownloadStatus.QUEUED, DownloadStatus.PAUSED
            ):
                if t.status == DownloadStatus.PAUSED:
                    self.resume_download(t.id)
                return t

        safe_id = "".join(c for c in remote_map.id if c.isalnum() or c in ("-", "_"))[:24] or "map"
        task_id = f"dl_{safe_id}_{int(time.time() * 1000)}"
        task = DownloadTask(
            id=task_id,
            remote_map=remote_map,
            total_bytes=remote_map.file_size,
            status=DownloadStatus.QUEUED,
        )
        self._tasks[task_id] = task
        self._save_queue()

        self.task_added.emit(task)
        self.queue_changed.emit()
        self._process_queue()
        return task

    def add_url_download(self, url: str, custom_name: str = "") -> DownloadTask:
        remote = DirectUrlAdapter.resolve_url_beatmap(url, custom_name)
        return self.add_download(remote)

    def pause_download(self, task_id: str):
        task = self._tasks.get(task_id)
        if not task or task.status not in (DownloadStatus.DOWNLOADING, DownloadStatus.QUEUED):
            return
        task.status = DownloadStatus.PAUSED
        task.is_paused = True
        task.speed_bytes_sec = 0.0
        worker = self._active_workers.pop(task_id, None)
        if worker:
            worker.pause()
        self._save_queue()
        self.task_updated.emit(task)
        self.queue_changed.emit()
        self._process_queue()

    def resume_download(self, task_id: str):
        task = self._tasks.get(task_id)
        if not task or task.status != DownloadStatus.PAUSED:
            return
        task.status = DownloadStatus.QUEUED
        task.is_paused = False
        self._save_queue()
        self.task_updated.emit(task)
        self.queue_changed.emit()
        self._process_queue()

    def cancel_download(self, task_id: str):
        task = self._tasks.get(task_id)
        if not task:
            return
        task.status = DownloadStatus.CANCELLED
        task.is_cancelled = True
        task.speed_bytes_sec = 0.0
        worker = self._active_workers.pop(task_id, None)
        if worker:
            worker.cancel()
        if task.temp_file and os.path.exists(task.temp_file):
            try:
                os.remove(task.temp_file)
            except Exception:
                pass
        self._save_queue()
        self.task_cancelled.emit(task)
        self.queue_changed.emit()
        self._process_queue()

    def remove_task(self, task_id: str):
        task = self._tasks.get(task_id)
        if not task:
            return
        if task.status in (DownloadStatus.DOWNLOADING, DownloadStatus.QUEUED):
            self.cancel_download(task_id)
        self._tasks.pop(task_id, None)
        self._save_queue()
        self.queue_changed.emit()

    def retry_download(self, task_id: str):
        task = self._tasks.get(task_id)
        if not task:
            return
        task.status = DownloadStatus.QUEUED
        task.is_paused = False
        task.is_cancelled = False
        task.downloaded_bytes = 0
        task.speed_bytes_sec = 0.0
        task.error_message = ""
        if task.temp_file and os.path.exists(task.temp_file):
            try:
                os.remove(task.temp_file)
            except Exception:
                pass
        self._save_queue()
        self.task_updated.emit(task)
        self.queue_changed.emit()
        self._process_queue()

    def clear_completed(self):
        to_del = [
            tid for tid, t in self._tasks.items()
            if t.status in (DownloadStatus.COMPLETED, DownloadStatus.CANCELLED, DownloadStatus.FAILED)
        ]
        for tid in to_del:
            del self._tasks[tid]
        self._save_queue()
        self.queue_changed.emit()

    def _process_queue(self):
        finished_workers = [tid for tid, w in self._active_workers.items() if not w.isRunning()]
        for tid in finished_workers:
            del self._active_workers[tid]

        available_slots = self.max_concurrent - len(self._active_workers)
        if available_slots <= 0:
            return

        for task in self._tasks.values():
            if available_slots <= 0:
                break
            if task.status == DownloadStatus.QUEUED and not task.is_paused and not task.is_cancelled:
                task.status = DownloadStatus.DOWNLOADING
                self.task_updated.emit(task)
                self.queue_changed.emit()

                worker = DownloadWorker(task, self.temp_dir, self)
                worker.progress.connect(self._on_worker_progress)
                worker.completed.connect(self._on_worker_completed)
                worker.paused.connect(self._on_worker_paused)
                worker.failed.connect(self._on_worker_failed)

                self._active_workers[task.id] = worker
                worker.start()
                available_slots -= 1

        self._save_queue()

    def _on_worker_progress(self, task_id: str, downloaded: int, total: int, speed: float):
        task = self._tasks.get(task_id)
        if task and task.status == DownloadStatus.DOWNLOADING:
            task.downloaded_bytes = downloaded
            if total > 0:
                task.total_bytes = total
            task.speed_bytes_sec = speed
            self.task_updated.emit(task)

    def _on_worker_paused(self, task_id: str, downloaded: int):
        self._active_workers.pop(task_id, None)
        task = self._tasks.get(task_id)
        if task:
            task.downloaded_bytes = downloaded
            task.speed_bytes_sec = 0.0
            task.status = DownloadStatus.PAUSED
            self._save_queue()
            self.task_updated.emit(task)
            self.queue_changed.emit()
        self._process_queue()

    def _on_worker_completed(self, task_id: str, temp_path: str):
        self._active_workers.pop(task_id, None)
        task = self._tasks.get(task_id)
        if not task or task.is_cancelled or task.is_paused:
            self._process_queue()
            return

        task.temp_file = temp_path
        actual_size = os.path.getsize(temp_path) if os.path.exists(temp_path) else task.downloaded_bytes
        task.downloaded_bytes = actual_size
        task.total_bytes = actual_size
        task.speed_bytes_sec = 0.0

        if self.auto_install:
            task.status = DownloadStatus.INSTALLING
            self.task_updated.emit(task)

            res = self.installer.install(temp_path, task.remote_map)
            if res.success:
                task.status = DownloadStatus.COMPLETED
                task.installed_file = res.destination_path
                self.task_completed.emit(task)
                self.task_installed.emit(task, res.metadata)
            else:
                task.status = DownloadStatus.FAILED
                task.error_message = res.message
                self.task_failed.emit(task, task.error_message)

            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
        else:
            # Move downloaded temp file into target downloads staging or keep extension
            dest_name = BeatmapInstaller.sanitize_filename(f"{task.artist} - {task.title}.{task.remote_map.format_hint}")
            dest_path = self.target_dir / dest_name
            try:
                self.target_dir.mkdir(parents=True, exist_ok=True)
                os.replace(temp_path, dest_path)
                task.installed_file = str(dest_path)
                task.status = DownloadStatus.COMPLETED
                self.task_completed.emit(task)
            except Exception as e:
                task.status = DownloadStatus.FAILED
                task.error_message = str(e)
                self.task_failed.emit(task, task.error_message)

        self._save_queue()
        self.queue_changed.emit()
        self._process_queue()

    def _on_worker_failed(self, task_id: str, error_message: str):
        self._active_workers.pop(task_id, None)
        task = self._tasks.get(task_id)
        if task:
            task.status = DownloadStatus.FAILED
            task.speed_bytes_sec = 0.0
            task.error_message = error_message
            self.task_failed.emit(task, error_message)

        self._save_queue()
        self.queue_changed.emit()
        self._process_queue()

    def get_all_tasks(self) -> List[DownloadTask]:
        return list(self._tasks.values())

    def get_active_tasks(self) -> List[DownloadTask]:
        return [
            t for t in self._tasks.values()
            if t.status in (DownloadStatus.DOWNLOADING, DownloadStatus.QUEUED, DownloadStatus.PAUSED,
                            DownloadStatus.EXTRACTING, DownloadStatus.INSTALLING)
        ]

    def get_active_count(self) -> int:
        return sum(
            1 for t in self._tasks.values()
            if t.status in (DownloadStatus.DOWNLOADING, DownloadStatus.QUEUED, DownloadStatus.EXTRACTING, DownloadStatus.INSTALLING)
        )

    def get_task(self, task_id: str) -> Optional[DownloadTask]:
        return self._tasks.get(task_id)

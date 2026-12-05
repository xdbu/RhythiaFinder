"""
RhythiaFinder - Unit Tests for Downloaders Subsystem
Tests models, validators, archive handling (Zip Slip protection), adapters, and registry.
"""

import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.core.downloaders.models import RemoteBeatmap, DownloadTask, DownloadStatus, SourceStatus
from src.core.downloaders.validator import BeatmapValidator
from src.core.downloaders.archive_handler import ArchiveHandler
from src.core.downloaders.source_registry import SourceRegistry
from src.core.downloaders.sources.direct_url import DirectUrlAdapter
from src.core.downloaders.sources.rhythia_db import RhythiaDBAdapter
from src.core.downloaders.sources.rhythians import RhythiansAdapter
from src.core.models import DifficultyTier


class TestDownloadersSubsystem(unittest.TestCase):
    def test_remote_beatmap_model(self):
        rb = RemoteBeatmap(
            id="test_1",
            title="Flow",
            artist="Creo",
            mapper="hoofrz",
            difficulty=DifficultyTier.TASUKETE,
            difficulty_name="Tasukete",
            bpm=172.0,
            note_count=1395,
            duration_ms=83000,
            is_quantum=True,
            file_size=4823449,
            download_url="https://example.com/flow.sspm"
        )
        self.assertEqual(rb.formatted_duration, "01:23")
        self.assertEqual(rb.formatted_size, "4.6 MB")
        d = rb.to_dict()
        self.assertEqual(d["title"], "Flow")
        rebuilt = RemoteBeatmap.from_dict(d)
        self.assertEqual(rebuilt.id, "test_1")
        self.assertEqual(rebuilt.difficulty, DifficultyTier.TASUKETE)

    def test_download_task_model(self):
        rb = RemoteBeatmap(
            id="test_1",
            title="Flow",
            artist="Creo",
            mapper="hoofrz",
            difficulty=DifficultyTier.TASUKETE,
            difficulty_name="Tasukete",
            bpm=172.0,
            note_count=1395,
            duration_ms=83000,
            is_quantum=True,
            file_size=1000,
            download_url="https://example.com/flow.sspm"
        )
        task = DownloadTask(id="task_1", remote_map=rb, total_bytes=1000, downloaded_bytes=500, status=DownloadStatus.DOWNLOADING, speed_bytes_sec=1048576)
        self.assertEqual(task.progress_pct, 50)
        self.assertEqual(task.formatted_speed, "1.0 MB/s")

    def test_validator_file_not_found(self):
        valid, msg, meta = BeatmapValidator.validate_file("D:/nonexistent_file_123.sspm")
        self.assertFalse(valid)
        self.assertIn("does not exist", msg)

    def test_validator_file_too_small(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"tiny")
            temp_path = f.name
        try:
            valid, msg, meta = BeatmapValidator.validate_file(temp_path)
            self.assertFalse(valid)
            self.assertIn("too small", msg)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def test_validator_invalid_magic_bytes(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"NOT_A_VALID_HEADER" * 10)
            temp_path = f.name
        try:
            valid, msg, meta = BeatmapValidator.validate_file(temp_path)
            self.assertFalse(valid)
            self.assertIn("does not match SSPM", msg)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def test_validator_valid_sample_map(self):
        sample = Path("D:/RhythiaFinder/sample_maps/Flow (Cut Ver.).sspm")
        if sample.exists():
            valid, msg, meta = BeatmapValidator.validate_file(str(sample))
            self.assertTrue(valid)
            self.assertIsNotNone(meta)
            self.assertEqual(meta.artist, "Creo")

    def test_archive_handler_zip_slip_protection(self):
        from src.core.downloaders.archive_handler import SecurityException
        # Create malicious zip with path traversal
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("../../evil.txt", "malicious payload")
        buf.seek(0)

        with tempfile.TemporaryDirectory() as target_dir:
            temp_zip = Path(target_dir) / "test_malicious.zip"
            temp_zip.write_bytes(buf.getvalue())

            with self.assertRaises(SecurityException):
                ArchiveHandler.safe_extract(str(temp_zip), target_dir)
            self.assertFalse(os.path.exists(os.path.join(target_dir, "..", "evil.txt")))

    def test_direct_url_adapter(self):
        remote = DirectUrlAdapter.resolve_url_beatmap("https://cdn.discordapp.com/attachments/123/456/Camellia%20-%20GHOST.sspm")
        self.assertEqual(remote.artist, "Camellia")
        self.assertIn("GHOST", remote.title)
        self.assertEqual(remote.source, "Direct URL")

    def test_source_registry_and_health(self):
        registry = SourceRegistry()
        sources = registry.get_sources()
        self.assertGreaterEqual(len(sources), 3)

        results = registry.search_all("GHOST")
        self.assertIsInstance(results, list)

        statuses = registry.health_check_all()
        self.assertIn("rhythia_com", statuses)
        self.assertIn("rhythia_ranked", statuses)
        self.assertIn("rhythia_popular", statuses)


if __name__ == "__main__":
    unittest.main()

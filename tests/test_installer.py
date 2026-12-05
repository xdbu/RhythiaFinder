"""
RhythiaFinder - Unit Tests for Beatmap Installer Pipeline
Tests safe installation, duplicate policies (RENAME, OVERWRITE, SKIP), and cache registration.
"""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from src.core.downloaders.installer import BeatmapInstaller, DuplicatePolicy
from src.core.downloaders.models import RemoteBeatmap
from src.core.models import DifficultyTier
from src.utils.cache import MetadataCache


class TestInstallerPipeline(unittest.TestCase):
    def setUp(self):
        self.temp_dest = tempfile.mkdtemp()
        self.cache_dir = tempfile.mkdtemp()
        self.cache = MetadataCache(self.cache_dir)
        self.installer = BeatmapInstaller(self.temp_dest, self.cache)
        self.sample_src = Path("D:/RhythiaFinder/sample_maps/Flow (Cut Ver.).sspm")

    def tearDown(self):
        shutil.rmtree(self.temp_dest, ignore_errors=True)
        shutil.rmtree(self.cache_dir, ignore_errors=True)

    def test_install_valid_beatmap(self):
        if not self.sample_src.exists():
            self.skipTest("Sample map not found")

        res = self.installer.install(str(self.sample_src))
        self.assertTrue(res.success)
        self.assertTrue(os.path.exists(res.destination_path))
        self.assertIsNotNone(res.metadata)
        self.assertEqual(res.metadata.artist, "Creo")
        self.assertFalse(res.is_duplicate)

        # Cache check
        cached = self.cache.get(res.destination_path, res.metadata.mtime, res.metadata.file_size)
        self.assertIsNotNone(cached)

    def test_duplicate_policy_rename(self):
        if not self.sample_src.exists():
            self.skipTest("Sample map not found")

        self.installer.duplicate_policy = DuplicatePolicy.RENAME
        res1 = self.installer.install(str(self.sample_src))
        self.assertTrue(res1.success)

        res2 = self.installer.install(str(self.sample_src))
        self.assertTrue(res2.success)
        self.assertNotEqual(res1.destination_path, res2.destination_path)
        self.assertTrue(res2.destination_path.endswith("(1).sspm"))

    def test_duplicate_policy_skip(self):
        if not self.sample_src.exists():
            self.skipTest("Sample map not found")

        self.installer.duplicate_policy = DuplicatePolicy.SKIP
        res1 = self.installer.install(str(self.sample_src))
        self.assertTrue(res1.success)

        res2 = self.installer.install(str(self.sample_src))
        self.assertTrue(res2.success)
        self.assertTrue(res2.is_duplicate)
        self.assertEqual(res1.destination_path, res2.destination_path)

    def test_duplicate_policy_overwrite(self):
        if not self.sample_src.exists():
            self.skipTest("Sample map not found")

        self.installer.duplicate_policy = DuplicatePolicy.OVERWRITE
        res1 = self.installer.install(str(self.sample_src))
        self.assertTrue(res1.success)

        res2 = self.installer.install(str(self.sample_src))
        self.assertTrue(res2.success)
        self.assertEqual(res1.destination_path, res2.destination_path)

    def test_sanitize_filename(self):
        dirty = 'My:Song/Title*?<name>|"test"'
        clean = BeatmapInstaller.sanitize_filename(dirty)
        for char in '<>:"/\\|?*':
            self.assertNotIn(char, clean)


if __name__ == "__main__":
    unittest.main()

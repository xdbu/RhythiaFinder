"""
Unit tests for DirectoryScanner and MetadataCache.
"""

import unittest
from pathlib import Path
from src.core.scanner import DirectoryScanner
from src.utils.cache import MetadataCache


class TestDirectoryScanner(unittest.TestCase):

    def setUp(self):
        self.sample_dir = Path("D:/RhythiaFinder/sample_maps")
        self.cache = MetadataCache(cache_dir="D:/RhythiaFinder/.cache_test")

    def tearDown(self):
        import shutil
        if Path("D:/RhythiaFinder/.cache_test").exists():
            shutil.rmtree("D:/RhythiaFinder/.cache_test", ignore_errors=True)

    def test_directory_scan_and_cache(self):
        scanner = DirectoryScanner(cache=self.cache)
        results = scanner.scan(str(self.sample_dir))
        self.assertGreaterEqual(len(results), 9)

        # Verify caching mechanism
        first_map = results[0]
        cached_entry = self.cache.get(first_map.file_path, first_map.mtime, first_map.file_size)
        self.assertIsNotNone(cached_entry)
        self.assertEqual(cached_entry.file_name, first_map.file_name)


if __name__ == "__main__":
    unittest.main()

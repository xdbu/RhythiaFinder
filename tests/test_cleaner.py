"""
Unit tests for RhythiaFinder StorageCleaner.
Uses isolated temporary fixtures so user cleanup in sample_maps never breaks tests.
"""

import shutil
import tempfile
import unittest
from pathlib import Path
from src.core.parser import MapParser
from src.core.cleaner import StorageCleaner


class TestStorageCleaner(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.test_dir = Path(self._tmp.name)

        src = Path("D:/RhythiaFinder/sample_maps/Camellia - GHOST.sspm")
        if src.exists():
            shutil.copy2(src, self.test_dir / "Camellia - GHOST.sspm")
            shutil.copy2(src, self.test_dir / "Camellia - GHOST (Copy).sspm")

        (self.test_dir / "Corrupted_Header_Map.sspm").write_bytes(b"NOT_SSPM" + b"\x00" * 64)
        (self.test_dir / "Zero_Byte_Broken.sspm").write_bytes(b"")

        files = list(self.test_dir.glob("*.sspm")) + list(self.test_dir.glob("*.zip"))
        self.maps = [MapParser.parse(str(f)) for f in files]

    def tearDown(self):
        self._tmp.cleanup()

    def test_cleaner_analysis(self):
        report = StorageCleaner.analyze(self.maps)
        self.assertGreater(report.total_files, 0)

        # Corrupted detection
        self.assertGreaterEqual(len(report.corrupted_files), 2)
        corrupted_names = [m.file_name for m in report.corrupted_files]
        self.assertIn("Corrupted_Header_Map.sspm", corrupted_names)
        self.assertIn("Zero_Byte_Broken.sspm", corrupted_names)

        # Duplicate detection
        self.assertGreaterEqual(len(report.duplicate_groups), 1)
        found_camellia_group = False
        for g in report.duplicate_groups:
            titles = [m.file_name for m in g.items]
            if any("Camellia - GHOST" in t for t in titles):
                found_camellia_group = True
                self.assertGreaterEqual(len(g.items), 2)
        self.assertTrue(found_camellia_group)


if __name__ == "__main__":
    unittest.main()

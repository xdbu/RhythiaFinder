"""
Unit tests for RhythiaFinder MapParser.
"""

import shutil
import tempfile
import unittest
from pathlib import Path
from src.core.parser import MapParser
from src.core.models import DifficultyTier, MapFormat


class TestMapParser(unittest.TestCase):

    def setUp(self):
        self.sample_dir = Path("D:/RhythiaFinder/sample_maps")
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_parse_valid_sspm(self):
        map_path = self.sample_dir / "Camellia - GHOST.sspm"
        self.assertTrue(map_path.exists())

        meta = MapParser.parse(str(map_path))
        self.assertFalse(meta.is_corrupt)
        self.assertEqual(meta.artist, "Camellia")
        self.assertIn("GHOST", meta.title)
        self.assertEqual(meta.difficulty, DifficultyTier.HARD)
        self.assertGreater(meta.bpm, 0)
        self.assertGreater(meta.note_count, 0)
        self.assertEqual(meta.format, MapFormat.SSPM_V2)

    def test_parse_quantum_sspm(self):
        map_path = self.sample_dir / "USAO - Cthulhu.sspm"
        meta = MapParser.parse(str(map_path))
        self.assertFalse(meta.is_corrupt)
        self.assertTrue(meta.is_quantum)
        self.assertEqual(meta.difficulty, DifficultyTier.TASUKETE)

    def test_parse_corrupted_header(self):
        map_path = self.tmp_dir / "Corrupted_Header_Map.sspm"
        map_path.write_bytes(b"BAD!header_bytes" + b"\x00" * 64)
        meta = MapParser.parse(str(map_path))
        self.assertTrue(meta.is_corrupt)
        self.assertIn("Invalid signature", meta.error_message)

    def test_parse_zero_byte_file(self):
        map_path = self.tmp_dir / "Zero_Byte_Broken.sspm"
        map_path.write_bytes(b"")
        meta = MapParser.parse(str(map_path))
        self.assertTrue(meta.is_corrupt)
        self.assertIn("0 bytes", meta.error_message)

    def test_parse_zip_map(self):
        map_path = self.sample_dir / "S3RL - MTC.zip"
        meta = MapParser.parse(str(map_path))
        self.assertFalse(meta.is_corrupt)
        self.assertEqual(meta.format, MapFormat.ZIP_ARCHIVE)
        self.assertIn("MTC", meta.title)


if __name__ == "__main__":
    unittest.main()

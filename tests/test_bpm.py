"""
Unit tests for BPM extraction and calculation.
"""

import unittest
from src.utils.bpm_detector import extract_bpm_from_text, calculate_bpm_from_notes


class TestBPMDetector(unittest.TestCase):

    def test_extract_bpm_from_text(self):
        self.assertEqual(extract_bpm_from_text("Camellia - GHOST (220 BPM)"), 220.0)
        self.assertEqual(extract_bpm_from_text("Freedom Dive [222.22 bpm]"), 222.22)
        self.assertEqual(extract_bpm_from_text("TheFatRat - Unity [BPM 105]"), 105.0)
        self.assertIsNone(extract_bpm_from_text("Panda Eyes - Colorblind"))

    def test_calculate_bpm_from_notes(self):
        # 120 BPM = 500ms per beat
        notes_120 = [(0, 0, 0), (1, 1, 500), (2, 2, 1000), (0, 1, 1500), (1, 2, 2000)]
        bpm = calculate_bpm_from_notes(notes_120)
        self.assertEqual(bpm, 120.0)

        # 200 BPM = 300ms per beat
        notes_200 = [(0, 0, 0), (1, 1, 300), (2, 2, 600), (1, 0, 900), (0, 2, 1200)]
        bpm_200 = calculate_bpm_from_notes(notes_200)
        self.assertEqual(bpm_200, 200.0)


if __name__ == "__main__":
    unittest.main()

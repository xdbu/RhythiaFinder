"""
GUI Integration tests for RhythiaFinder MainWindow and tabs.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from src.ui.main_window import MainWindow
from src.utils.settings import AppSettings


class TestUIIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self._settings_path = AppSettings.default_file()
        self._settings_backup = self._settings_path.read_bytes() if self._settings_path.exists() else None
        self.window = MainWindow("D:/RhythiaFinder/sample_maps")

    def tearDown(self):
        self.window.close()
        if self._settings_backup is not None:
            self._settings_path.write_bytes(self._settings_backup)

    def test_window_components_initialized(self):
        self.assertIsNotNone(self.window.sidebar)
        self.assertIsNotNone(self.window.library_header)
        self.assertIsNotNone(self.window.right_sidebar)
        self.assertIsNotNone(self.window.playback_bar)
        self.assertIsNotNone(self.window.discover_view)
        self.assertIsNotNone(self.window.collections_view)
        self.assertIsNotNone(self.window.cleaner_view)

    def test_tab_switching(self):
        # 0: Beatmaps, 1: Discover, 2: Collections, 3: Cleaner
        for tab_idx in [0, 1, 2, 3]:
            self.window.sidebar.set_active_tab(tab_idx)
            self.assertEqual(self.window.stack.currentIndex(), tab_idx)


if __name__ == "__main__":
    unittest.main()

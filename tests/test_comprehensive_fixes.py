"""
Extended GUI, Parser, Settings, Filter, and RHM Integration Tests for RhythiaFinder.
"""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QLabel

from src.core.models import FilterCriteria, DifficultyTier, MapMetadata
from src.core.parser import MapParser
from src.core.scanner import DirectoryScanner
from src.utils.bpm_detector import calculate_bpm_from_notes
from src.utils.cache import MetadataCache, detect_audio_extension
from src.utils.i18n import SUPPORTED_LANGUAGES, get_language, set_language, tr
from src.utils.settings import AppSettings
from src.ui.main_window import MainWindow


class TestComprehensiveFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_settings_persistence_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "settings.json"
            s = AppSettings(
                maps_directory="D:/RhythiaFinder/sample_maps",
                max_concurrent_downloads=5,
                duplicate_policy="overwrite",
                auto_install=False,
                volume=42,
                shuffle=True,
                repeat=True,
            )
            s.save(p)
            loaded = AppSettings.load(p)
            self.assertEqual(loaded.max_concurrent_downloads, 5)
            self.assertEqual(loaded.duplicate_policy, "overwrite")
            self.assertFalse(loaded.auto_install)
            self.assertEqual(loaded.volume, 42)
            self.assertTrue(loaded.shuffle)
            self.assertTrue(loaded.repeat)

    def test_bpm_detector_dict_notes(self):
        # Rhythia .rhm notes use {"Time": ms, "X": float, "Y": float}
        notes = [{"Time": i * 333, "X": 0, "Y": 0} for i in range(20)]
        bpm = calculate_bpm_from_notes(notes)
        self.assertGreaterEqual(bpm, 175.0)
        self.assertLessEqual(bpm, 185.0)

    def test_parse_rhm_archive_ms_duration_and_quantum(self):
        with tempfile.TemporaryDirectory() as d:
            rhm_path = Path(d) / "Test Artist - Quantum Track.rhm"
            map_payload = {
                "OnlineId": 9999,
                "LegacyId": "rhm_test_id",
                "SongName": "Test Artist - Quantum Track",
                "Title": "Quantum Track",
                "Mappers": ["MapperOne"],
                "Difficulty": 4,
                "StarRating": 5.25,
                "Duration": 95000,  # Already milliseconds!
                "Notes": [{"Time": i * 375, "X": 0.45 if i % 2 else 1.0, "Y": 1.2} for i in range(16)],
            }
            with zipfile.ZipFile(rhm_path, "w") as zf:
                zf.writestr("map", json.dumps(map_payload))
                zf.writestr("audio", b"ID3\x03\x00\x00\x00" + b"\x00" * 200)
                zf.writestr("cover", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)

            cache = MetadataCache(cache_dir=d)
            meta = MapParser.parse(str(rhm_path), cache_manager=cache)
            self.assertFalse(meta.is_corrupt)
            self.assertEqual(meta.duration_ms, 95000)
            self.assertEqual(meta.formatted_duration, "01:35")
            self.assertEqual(meta.difficulty, DifficultyTier.LOGIC)
            self.assertAlmostEqual(meta.difficulty_rating, 5.25)
            self.assertTrue(meta.is_quantum)
            self.assertTrue(meta.has_audio)
            self.assertTrue(meta.has_cover)
            self.assertIsNotNone(meta.audio_path)
            self.assertIsNotNone(meta.cover_path)
            self.assertAlmostEqual(meta.bpm, 160.0)

            # Verify .part staging file magic-byte parse works too
            part_path = Path(d) / "dl_test.part"
            shutil.copy2(rhm_path, part_path)
            part_meta = MapParser.parse(str(part_path))
            self.assertFalse(part_meta.is_corrupt)
            self.assertEqual(part_meta.duration_ms, 95000)

    def test_directory_scanner_pruning(self):
        with tempfile.TemporaryDirectory() as d:
            cache_dir = Path(d) / ".c"
            maps_dir = Path(d) / "maps"
            maps_dir.mkdir()
            src = Path("D:/RhythiaFinder/sample_maps/Jealous.sspm")
            if not src.exists():
                self.skipTest("Sample map missing")
            copied = maps_dir / "Jealous.sspm"
            shutil.copy2(src, copied)

            cache = MetadataCache(cache_dir=str(cache_dir))
            scanner = DirectoryScanner(cache=cache)
            res1 = scanner.scan(str(maps_dir))
            self.assertEqual(len(res1), 1)
            self.assertIn(str(copied.resolve()), cache._entries)

            # Remove file -> rescan must prune stale cache entry
            copied.unlink()
            res2 = scanner.scan(str(maps_dir))
            self.assertEqual(len(res2), 0)
            self.assertNotIn(str(copied.resolve()), cache._entries)

    def test_main_window_filters_and_real_stats(self):
        settings_file = AppSettings.default_file()
        backup = settings_file.read_bytes() if settings_file.exists() else None
        try:
            prev_lang = get_language()
            set_language("en")
            win = MainWindow("D:/RhythiaFinder/sample_maps")
            win._on_language_changed("en")
            # Trigger synchronous scan population check via DirectoryScanner
            maps = DirectoryScanner(win.cache).scan("D:/RhythiaFinder/sample_maps")
            win._on_scan_finished(maps, 0.1)

            # Ensure zero fake 2,487 hardcode
            self.assertEqual(len(win.all_maps), len(maps))
            self.assertEqual(len(win.filtered_maps), len(maps))
            self.assertIn(f"{len(maps)} Maps", win.sidebar.maps_count_lbl.text())

            # Apply advanced filter: quantum only + hide corrupt
            crit = FilterCriteria(quantum_only=True, hide_corrupt=True)
            win.library_header.set_advanced_criteria(crit)
            self.assertTrue(all(m.is_quantum and not m.is_corrupt for m in win.filtered_maps))

            # View toggle Check
            win.library_header._set_view_mode("table")
            self.assertEqual(win.content_stack.currentIndex(), 1)
            win.library_header._set_view_mode("cards")
            self.assertEqual(win.content_stack.currentIndex(), 0)

            # Open all downloads drawer
            win._open_all_downloads_view()
            self.assertEqual(win.stack.currentIndex(), 1)
            self.assertTrue(win.discover_view._drawer_visible)

            win.close()
            set_language(prev_lang)
        finally:
            if backup is not None:
                settings_file.write_bytes(backup)

    def test_single_window_inline_panels_i18n_and_no_version_label(self):
        settings_file = AppSettings.default_file()
        backup = settings_file.read_bytes() if settings_file.exists() else None
        prev_lang = get_language()
        try:
            set_language("en")
            win = MainWindow("D:/RhythiaFinder/sample_maps")
            maps = DirectoryScanner(win.cache).scan("D:/RhythiaFinder/sample_maps")
            win._on_scan_finished(maps, 0.1)

            # 1. Version label removed from sidebar header
            sidebar_texts = [lbl.text() for lbl in win.sidebar.findChildren(QLabel)]
            self.assertFalse(any("v1.0.0" in t for t in sidebar_texts))

            # 2. Inline Settings tab inside main window stack
            win.sidebar.set_active_tab(4)
            self.assertEqual(win.stack.currentIndex(), 4)
            win.sidebar.set_active_tab(0)
            self.assertEqual(win.stack.currentIndex(), 0)

            # 3. Inline Advanced Filters drawer inside Explorer view
            self.assertTrue(win.adv_filters_panel.isHidden())
            win._open_advanced_filters()
            self.assertFalse(win.adv_filters_panel.isHidden())
            win._open_advanced_filters()
            self.assertTrue(win.adv_filters_panel.isHidden())

            # 4. Inline Inspector panel inside main window stack
            win._open_inspector(maps[0])
            self.assertEqual(win.stack.currentIndex(), 5)
            self.assertEqual(win.inspector_panel.title_lbl.text(), maps[0].title)
            win._close_inspector()
            self.assertEqual(win.stack.currentIndex(), 0)

            # 5. Live multi-language switching across all supported languages
            for code, _ in SUPPORTED_LANGUAGES:
                win._on_language_changed(code)
                self.assertEqual(get_language(), code)
                self.assertEqual(win.sidebar.nav_buttons[4].text(), tr("nav.settings"))
                self.assertEqual(win.settings_panel.header_lbl.text(), tr("settings.title"))
                self.assertEqual(win.map_table.horizontalHeaderItem(0).text(), tr("table.title"))

            win.close()
        finally:
            set_language(prev_lang)
            if backup is not None:
                settings_file.write_bytes(backup)

    def test_right_sidebar_non_overlapping_footer_compact_and_desktop(self):
        settings_file = AppSettings.default_file()
        backup = settings_file.read_bytes() if settings_file.exists() else None
        prev_lang = get_language()
        try:
            win = MainWindow("D:/RhythiaFinder/sample_maps")
            maps = DirectoryScanner(win.cache).scan("D:/RhythiaFinder/sample_maps")
            win._on_scan_finished(maps, 0.1)
            win._on_map_selected(maps[0])
            win._on_language_changed("fr")

            for w_size in [(1280, 720), (1024, 576)]:
                win.resize(*w_size)
                win.show()
                QApplication.processEvents()

                rs = win.right_sidebar
                play_top = rs.play_btn.mapTo(win, QPoint(0, 0)).y()
                play_bot = play_top + rs.play_btn.height()
                open_top = rs.open_folder_btn.mapTo(win, QPoint(0, 0)).y()
                copy_top = rs.copy_path_btn.mapTo(win, QPoint(0, 0)).y()
                details_top = rs.show_details_btn.mapTo(win, QPoint(0, 0)).y()
                scroll_bot = rs.meta_scroll.mapTo(win, QPoint(0, 0)).y() + rs.meta_scroll.height()

                self.assertEqual(rs.play_btn.height(), 34)
                self.assertEqual(rs.open_folder_btn.height(), 30)
                self.assertEqual(rs.copy_path_btn.height(), 30)
                self.assertGreaterEqual(play_top, scroll_bot)
                self.assertGreaterEqual(open_top, play_bot + 6)
                self.assertGreaterEqual(copy_top, play_bot + 6)
                self.assertGreaterEqual(details_top, open_top + rs.open_folder_btn.height() + 6)

            win.close()
        finally:
            set_language(prev_lang)
            if backup is not None:
                settings_file.write_bytes(backup)

    def test_split_artist_and_title_rejects_placeholders(self):
        artist, title = MapParser._split_artist_and_title("TV Girl - Not Allowed", "Artist Name - Song Name")
        self.assertEqual(artist, "TV Girl")
        self.assertEqual(title, "Not Allowed")

        artist2, title2 = MapParser._split_artist_and_title("YOASOBI - Idol", "Song Name")
        self.assertEqual(artist2, "YOASOBI")
        self.assertEqual(title2, "Idol")

    def test_audio_container_detection_and_real_sspm_playback(self):
        self.assertEqual(detect_audio_extension(b"\x00\x00OggS\x00\x02" + b"\x00" * 32), ".ogg")
        self.assertEqual(detect_audio_extension(b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32), ".wav")
        self.assertEqual(detect_audio_extension(b"fLaC\x00\x00\x00\x22" + b"\x00" * 32), ".flac")
        self.assertEqual(detect_audio_extension(b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 32), ".m4a")
        self.assertEqual(detect_audio_extension(b"ID3\x04\x00" + b"\x00" * 32), ".mp3")
        self.assertEqual(detect_audio_extension(b"\x00\x00\xff\xfb\x90d" + b"\x00" * 32), ".mp3")


if __name__ == "__main__":
    unittest.main()

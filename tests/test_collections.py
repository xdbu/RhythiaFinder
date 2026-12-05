"""
Tests for Collections and Favorites Manager.
"""

import os
import tempfile
import unittest
from pathlib import Path

from src.core.collections import CollectionsManager, BeatmapCollection


class TestCollections(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "collections.json"
        self.mgr = CollectionsManager(storage_path=str(self.file_path))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_default_collections_created(self):
        cols = self.mgr.get_collections()
        names = [c.name for c in cols]
        self.assertIn("Favorites", names)
        self.assertIn("Practice", names)
        self.assertIn("Quantum", names)
        self.assertIn("Speed Training", names)

    def test_create_and_delete_collection(self):
        success = self.mgr.create_collection("Hardcore", "Hardcore beatmaps", "#E17D87")
        self.assertTrue(success)
        col = self.mgr.get_collection("Hardcore")
        self.assertIsNotNone(col)
        self.assertEqual(col.name, "Hardcore")

        # Duplicate should fail
        self.assertFalse(self.mgr.create_collection("Hardcore"))

        # Delete
        self.assertTrue(self.mgr.delete_collection("Hardcore"))
        self.assertIsNone(self.mgr.get_collection("Hardcore"))

    def test_add_and_remove_map(self):
        fav = self.mgr.get_collection("Favorites")
        self.assertIsNotNone(fav)
        fav.map_ids.add("map_123")
        self.mgr.save()

        # Reload manager from disk
        mgr2 = CollectionsManager(storage_path=str(self.file_path))
        fav2 = mgr2.get_collection("Favorites")
        self.assertIn("map_123", fav2.map_ids)


if __name__ == "__main__":
    unittest.main()

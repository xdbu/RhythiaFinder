"""
Tests for Discover platform adapter and community catalog.
"""

import unittest
from src.core.discover import CommunityRepositoryAdapter
from src.core.models import DifficultyTier


class TestDiscover(unittest.TestCase):
    def setUp(self):
        self.adapter = CommunityRepositoryAdapter()

    def test_catalog_loaded(self):
        self.assertGreater(len(self.adapter.CATALOG), 0)

    def test_search_by_title(self):
        results = self.adapter.search(query="Flow")
        self.assertTrue(any("Flow" in r.title for r in results))

    def test_search_by_artist(self):
        results = self.adapter.search(query="Creo")
        self.assertTrue(any("Creo" in r.artist for r in results))

    def test_search_by_difficulty(self):
        results = self.adapter.search(difficulty=DifficultyTier.TASUKETE)
        self.assertTrue(all(r.difficulty == DifficultyTier.TASUKETE for r in results))

    def test_featured_and_recent(self):
        featured = self.adapter.get_featured()
        self.assertGreater(len(featured), 0)
        recent = self.adapter.get_recent()
        self.assertGreater(len(recent), 0)


if __name__ == "__main__":
    unittest.main()

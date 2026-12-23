import unittest
from unittest.mock import patch

from app.services.home import postgres_home_snapshot
from app.services.search_service import quick_movies


class PublicFastPathsTests(unittest.TestCase):
    def test_home_reuses_only_public_snapshot_until_expiry(self):
        featured = {"movieId": 109487, "poster": "/poster", "wide": False, "title": "Interstellar",
                    "year": 2014, "genres": ["Khoa học viễn tưởng"], "average_rating": 4,
                    "rating_count": 1, "lead": "Khoa học viễn tưởng", "summary": ""}
        with patch("app.services.home._home_cache") as cache, patch(
                "app.services.home.home_movies", return_value=([featured], {109487}, 9742)) as fetch:
            cache.get.return_value = None
            first = postgres_home_snapshot()
            cache.get.return_value = first
            self.assertIs(postgres_home_snapshot(), first)
            fetch.assert_called_once()
            self.assertEqual(first[1:], ({109487: "Phim tương tự"}, 9742))

    def test_quick_keeps_rank_and_six_item_limit(self):
        from app.services.search_service import search_movies
        for query in ("toy", "1995", "  Amélie  ", "!!!"):
            with self.subTest(query=query):
                self.assertEqual(quick_movies(query), search_movies({"q": query, "page_size": 6})["items"])

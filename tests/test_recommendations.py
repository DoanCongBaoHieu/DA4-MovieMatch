import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

from fastapi import HTTPException

from da4_ml.lookup import _index
from app.routers.recommendations import recommendations_page, similar_movies
from app.services.movie_service import movie_catalog
from app.services.recommendation_service import recommend


class RecommendationsTests(unittest.TestCase):
    def test_toy_story_uses_original_rank_and_movie_catalog(self):
        result = similar_movies(1, 1)
        self.assertEqual(result["source"], "collaborative")
        item, = result["items"]
        self.assertEqual((item["movieId"], item["rank"], item["common_raters"]), (3114, 1, 81))
        self.assertAlmostEqual(item["similarity"], 0.372693)
        self.assertEqual(item["rating_count"], movie_catalog()[3114]["rating_count"])
        self.assertTrue(item["genres"])

    def test_interstellar_results_exclude_source_and_duplicates(self):
        result = similar_movies(109487)
        ids = [movie["movieId"] for movie in result["items"]]
        self.assertEqual(result["source"], "collaborative")
        self.assertEqual(ids[0], 97938)
        self.assertEqual(len(ids), 20)
        self.assertEqual(len(set(ids)), 20)
        self.assertNotIn(109487, ids)

    def test_la_la_land_fallback_has_no_model_fields(self):
        result = similar_movies(164909, 6)
        self.assertEqual(result["source"], "genre_fallback")
        self.assertEqual(len(result["items"]), 6)
        for item in result["items"]:
            self.assertNotIn("similarity", item)
            self.assertNotIn("rank", item)
            self.assertNotEqual(item["movieId"], 164909)

    def test_unknown_film_returns_404(self):
        with self.assertRaises(HTTPException) as error:
            similar_movies(9999999)
        self.assertEqual(error.exception.status_code, 404)
        self.assertEqual(recommendations_page("9999999").status_code, 404)

    def test_missing_table_is_unavailable_and_logged(self):
        _index.cache_clear()
        self.addCleanup(_index.cache_clear)
        with TemporaryDirectory() as folder:
            with (
                patch("da4_ml.lookup.TABLE", Path(folder) / "similarities_ready.csv"),
                patch("app.services.recommendation_service._retry_at", 0),
                patch("app.services.home.tmdb_token", return_value=""),
                self.assertLogs("app.services.recommendation_service", level="WARNING") as log,
            ):
                result = recommend(movie_catalog()[1])
                self.assertEqual(result, {"movie_id": 1, "source": "unavailable", "items": []})
                self.assertIn("Gợi ý chưa khả dụng", recommendations_page("1"))
        self.assertEqual(len(log.output), 1)
        self.assertIn("similarities_ready.csv", log.output[0])

    def test_results_page_labels_collaborative_and_genre_sources(self):
        online_template = "app.services.home.tmdb_token"
        with patch(online_template, return_value=""):
            self.assertIn("Phim tương tự", recommendations_page("1"))
            self.assertIn("Phim cùng thể loại", recommendations_page("164909"))

    def test_api_bounds_registered_in_openapi(self):
        from app.main import app
        operation = app.openapi()["paths"]["/api/movies/{movie_id}/similar"]["get"]
        limit = next(parameter["schema"] for parameter in operation["parameters"] if parameter["name"] == "limit")
        self.assertEqual((limit["minimum"], limit["maximum"], limit["default"]), (1, 20, 20))

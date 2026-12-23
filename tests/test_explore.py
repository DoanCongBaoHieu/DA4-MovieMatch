import unittest
from fastapi import HTTPException, Request

from app.routers.movies import explore, filter_chips, movie_details, quick_search
from app.services.movie_service import filter_options
from app.services.movie_service import movie_catalog
from app.services.search_service import search_filters, search_movies


class ExploreTests(unittest.TestCase):
    def test_advanced_filter_votes_year_and_query(self):
        result = search_movies({"q": "Toy Story", "genre": ["Action", "Animation"],
                                "year": "1995", "min_rating": "3.5", "min_votes": "200"})
        self.assertEqual([movie["movieId"] for movie in result["items"]], [1])
        self.assertEqual(search_movies({"q": "Toy Story", "year": "1995", "min_votes": "200"})["total"], 1)
        for threshold in (10, 50, 100, 200):
            result = search_movies({"min_votes": str(threshold)})
            self.assertTrue(result["items"])
            self.assertTrue(all(movie["rating_count"] >= threshold for movie in result["items"]))

    def test_years_are_real_and_invalid_bounds_are_safe(self):
        years = filter_options()["years"]
        self.assertEqual(years, sorted({movie["year"] for movie in movie_catalog().values()
                                        if movie["year"] is not None}, reverse=True))
        missing = next(year for year in range(min(years), max(years)) if year not in years)
        self.assertIsNone(search_filters({"year": str(missing)})["year_from"])
        self.assertIsNone(search_filters({"year_from": str(missing)})["year_from"])
        bounded = search_filters({"year_from": 2000, "year_to": 1995})
        self.assertEqual((bounded["year_from"], bounded["year_to"]), (1995, 2000))

    def test_chips_and_reset_preserve_query_and_remove_only_one_condition(self):
        filters = search_filters({"q": "Toy Story", "genre": ["Animation", "Comedy"],
                                  "min_votes": 200, "sort": "rating"})
        chips = dict(filter_chips(filters, dict(filter_options()["genres"])))
        self.assertIn("q=Toy+Story", chips["Hoạt hình"])
        self.assertIn("genre=Comedy", chips["Hoạt hình"])
        self.assertNotIn("Animation", chips["Hoạt hình"])
        self.assertNotIn("sort=rating", chips["Sắp xếp: Điểm cao nhất"])
        page = explore(Request({"type": "http", "query_string": b"q=Toy+Story&min_votes=200&filters=open"}))
        self.assertIn('id="advanced-filters"', page)
        self.assertIn('href="/explore?q=Toy+Story"', page)

    def test_rating_filters_exclude_unrated(self):
        unrated = next(movie for movie in movie_catalog().values() if movie["rating_count"] == 0)
        query = unrated["title"]
        self.assertIn(unrated["movieId"], {m["movieId"] for m in search_movies({"q": query})["items"]})
        for minimum in (3.0, 3.5, 4.0, 4.5):
            result = search_movies({"min_rating": minimum, "sort": "rating"})
            self.assertTrue(all(m["average_rating"] >= minimum for m in result["items"]))
        self.assertNotIn(unrated["movieId"], {m["movieId"] for m in search_movies({"q": query, "min_rating": 3})["items"]})

    def test_each_explicit_sort_is_used(self):
        from app.catalog import normalize_title

        for sort, key, reverse in (
            ("popular", lambda m: m["rating_count"], True),
            ("rating", lambda m: m["average_rating"], True),
            ("newest", lambda m: m["year"], True),
            ("oldest", lambda m: m["year"], False),
            ("az", lambda m: normalize_title(m["title"]), False),
            ("za", lambda m: normalize_title(m["title"]), True),
        ):
            with self.subTest(sort=sort):
                items = search_movies({"sort": sort, "year_from": 1990, "min_rating": 3})["items"]
                self.assertTrue(items)
                keys = [key(movie) for movie in items]
                self.assertEqual(keys, sorted(keys, reverse=reverse))
    def test_full_catalog_keeps_unrated_and_missing_posters(self):
        movies = movie_catalog()
        self.assertEqual(len(movies), 9742)
        self.assertEqual(sum(movie["rating_count"] for movie in movies.values()), 100836)
        self.assertTrue(any(movie["average_rating"] is None and movie["rating_count"] == 0
                            for movie in movies.values()))
        self.assertTrue(any(movie["poster"] is None for movie in movies.values()))
        self.assertEqual(movies[1]["imdbId"], "0114709")

    def test_title_and_year_search(self):
        self.assertEqual(search_movies({"q": "  INCEPTION  "})["items"][0]["movieId"], 79132)
        self.assertEqual(search_movies({"q": " the   matrix "})["items"][0]["movieId"], 2571)
        self.assertTrue(all(movie["year"] == 1999 for movie in search_movies({"q": "1999"})["items"]))
        self.assertEqual(search_movies({"q": "Amelie"})["items"][0]["movieId"], 4973)

    def test_filters_and_order(self):
        result = search_movies({"genre": ["Action", "Comedy"], "year_from": 1995,
                                "year_to": 2000, "min_rating": 4, "min_votes": 50,
                                "sort": "rating"})
        self.assertGreater(result["total"], 0)
        movies = result["items"]
        for movie in movies:
            self.assertTrue({"Action", "Comedy"}.intersection(movie["genre_keys"]))
            self.assertTrue(1995 <= movie["year"] <= 2000)
            self.assertGreaterEqual(movie["average_rating"], 4)
            self.assertGreaterEqual(movie["rating_count"], 50)
        keys = [(-movie["average_rating"], movie["movieId"]) for movie in movies]
        self.assertEqual(keys, sorted(keys))

    def test_pagination_and_invalid_inputs(self):
        result = search_movies({"page": 9999})
        self.assertEqual((result["page"], result["total_pages"], len(result["items"])), (406, 406, 22))
        self.assertEqual(search_movies({"page": "-2", "page_size": 999})["page_size"], 48)
        self.assertEqual(search_movies({"page": "abc"})["page"], 1)
        self.assertEqual(search_movies({"page": 2})["items"][0],
                         search_movies({"page_size": 48})["items"][24])

    def test_quick_search_limit_and_missing_movie(self):
        self.assertEqual(len(quick_search("star")["items"]), 6)
        self.assertEqual(quick_search("  "), {"items": []})
        with self.assertRaises(HTTPException) as error:
            movie_details(9999999)
        self.assertEqual(error.exception.status_code, 404)

    def test_movie_without_local_art_has_no_poster_url(self):
        movie = movie_details(2)
        self.assertEqual(movie["title"], "Jumanji")
        self.assertIsNone(movie["poster"])

    def test_explore_template_renders_catalog_and_empty_states(self):
        def render(query):
            return explore(Request({"type": "http", "query_string": query}))

        self.assertIn("Hiển thị 1–24 trong 9.742 phim", render(b""))
        self.assertIn("Chưa tìm thấy phim phù hợp", render(b"q=xyz-no-movie-123"))

import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch
from urllib.error import HTTPError

from app.routers.movies import movie_metadata, movie_page
from app.services.cache_service import TTLCache
from app.services.movie_service import movie_catalog, related_movies
from app.services.tmdb_service import TMDBService, fetch_movie


class TMDBTests(unittest.TestCase):
    def test_token_is_only_in_backend_authorization_header(self):
        with patch("app.services.tmdb_service.build_opener") as opener:
            connect = opener.return_value.open
            connect.return_value.__enter__.return_value.read.return_value = b"{}"
            self.assertEqual(fetch_movie(157336, "vi-VN", "test-ca"), {})
            request = connect.call_args.args[0]
            self.assertEqual(request.get_header("Authorization"), "Bearer test-ca")
            self.assertNotIn("test-ca", request.full_url)
            self.assertIn("/3/movie/157336?", request.full_url)
            self.assertEqual(connect.call_args.kwargs["timeout"], 2)
    def test_unconfigured_and_missing_mapping_do_not_fetch(self):
        def unexpected(*args):
            self.fail("Unexpected TMDB call")

        self.assertEqual(TMDBService("", unexpected).get(157336)["status"], "disabled")
        self.assertEqual(TMDBService("test-ca", unexpected).get(None)["status"], "missing")

    def test_localization_cache_and_safe_assets(self):
        calls = []

        def fetch(id_, language, token):
            calls.append((id_, language))
            if language == "vi-VN":
                return {"title": "Hố đen", "poster_path": "//wrong.example/a.jpg"}
            return {"title": "English title", "original_title": "Interstellar", "overview": "Overview",
                    "poster_path": "/poster.jpg", "runtime": 169,
                    "videos": {"results": [{"site": "YouTube", "type": "Trailer", "official": True,
                                            "key": "abcdefghijk"}]}}

        service = TMDBService("test-ca", fetch)
        result = service.get(157336)
        metadata = result["metadata"]
        self.assertEqual(metadata["title"], "Hố đen")
        self.assertEqual(metadata["overview"], "Overview")
        self.assertEqual(metadata["poster"], "https://image.tmdb.org/t/p/w500/poster.jpg")
        self.assertEqual(metadata["trailer"], "abcdefghijk")
        self.assertIsNone(metadata["backdrop"])
        self.assertNotIn("test-ca", str(result))
        self.assertEqual(service.get(157336), result)
        self.assertEqual(calls, [(157336, "vi-VN"), (157336, "en-US")])

    def test_timeout_returns_fallback_and_has_negative_cache(self):
        calls = []

        def timeout(*args):
            calls.append(args)
            raise TimeoutError()

        service = TMDBService("test-ca", timeout)
        for _ in range(2):
            self.assertEqual(service.get(1)["status"], "unavailable")
        self.assertEqual(len(calls), 1)

    def test_retry_after_cools_down_all_movies(self):
        clock = [0]
        calls = []

        def rate_limited(*args):
            calls.append(args)
            raise HTTPError("", 429, "limited", {"Retry-After": "90"}, None)

        service = TMDBService("test-ca", rate_limited, clock=lambda: clock[0])
        service.get(1)
        clock[0] = 89
        self.assertEqual(service.get(2)["status"], "unavailable")
        self.assertEqual(len(calls), 1)
        clock[0] = 91
        service.get(2)
        self.assertEqual(len(calls), 2)

    def test_auth_errors_and_not_found_are_not_retried(self):
        for code in (401, 403, 404, 500):
            with self.subTest(code=code):
                calls = []

                def fail(*args):
                    calls.append(args)
                    raise HTTPError("", code, "test-ca", {}, None)

                service = TMDBService("test-ca", fail)
                expected = {"status": "missing" if code == 404 else "unavailable"}
                self.assertEqual(service.get(1), expected)
                self.assertEqual(service.get(1), expected)
                self.assertEqual(len(calls), 1)

    def test_parallel_duplicate_does_not_contact_upstream(self):
        waiting, release = Event(), Event()

        def fetch(*args):
            waiting.set()
            if not release.wait(3):
                raise TimeoutError()
            return {}

        service = TMDBService("test-ca", fetch)
        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(service.get, 1, "en-US")
            try:
                self.assertTrue(waiting.wait(3))
                self.assertEqual(service.get(1, "en-US"), {"status": "busy"})
            finally:
                release.set()
            self.assertEqual(task.result(timeout=3)["status"], "ok")

    def test_cache_capacity_and_expiry(self):
        now = [0]
        cache = TTLCache(2, lambda: now[0])
        cache.set(1, "one", 5)
        cache.set(2, "two", 5)
        self.assertEqual(cache.get(1), "one")
        cache.set(3, "three", 5)
        self.assertIsNone(cache.get(2))
        now[0] = 5
        self.assertIsNone(cache.get(1))

    def test_missing_trailer_cannot_turn_into_an_embed(self):
        service = TMDBService("test-ca", lambda *_: {
            "videos": {"results": [{"key": "not/youtube", "site": "YouTube", "type": "Trailer"}]},
        })
        self.assertEqual(service.get(1)["metadata"]["trailer"], "")


class MoviePageTests(unittest.TestCase):
    def test_interstellar_mapping_and_movie_page_do_not_wait_for_tmdb(self):
        movie = movie_catalog()[109487]
        self.assertEqual(movie["tmdbId"], 157336)
        with patch("app.routers.movies.tmdb_service", side_effect=AssertionError("Unexpected request")):
            document = movie_page("109487")
        self.assertIn("Interstellar", document)
        self.assertIn("3,99/5", document)
        self.assertIn("73 lượt đánh giá", document)
        self.assertNotIn("<iframe", document)
        self.assertEqual(movie_page("missing-id").status_code, 404)

    def test_missing_mapping_returns_fallback(self):
        from fastapi.responses import Response

        movie = next(movie for movie in movie_catalog().values() if movie["tmdbId"] is None)
        response = Response()
        with patch("app.routers.movies.tmdb_service", return_value=TMDBService("")):
            self.assertEqual(movie_metadata(movie["movieId"], response), {"status": "missing"})
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertIn("movie-detail", movie_page(str(movie["movieId"])))

    def test_successful_metadata_can_be_reused_by_browser(self):
        from fastapi.responses import Response

        response = Response()
        with patch("app.routers.movies.tmdb_service") as service:
            service.return_value.get.return_value = {"status": "ok", "metadata": {}}
            self.assertEqual(movie_metadata(109487, response)["status"], "ok")
        self.assertEqual(response.headers["Cache-Control"], "public, max-age=120")

    def test_same_genre_results_are_distinct(self):
        movie = movie_catalog()[109487]
        related = related_movies(movie)
        ids = {item["movieId"] for item in related}
        self.assertEqual(len(ids), len(related))
        self.assertLessEqual(len(ids), 6)
        self.assertNotIn(movie["movieId"], ids)
        self.assertTrue(all(set(movie["genre_keys"]).intersection(item["genre_keys"]) for item in related))

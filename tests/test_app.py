"""Kiểm tra dữ liệu hiển thị và hai cách mở trang."""
import json
import re
import unittest

from app.catalog import ART
from app.main import catalog, health, home, render_home


class MovieMatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalog()
        cls.movies = {m["id"]: m for m in cls.data["movies"]}

    def test_health(self):
        self.assertEqual(health(), {"status": "ok", "movies": 36})

    def test_interstellar(self):
        film = self.movies[109487]
        self.assertEqual((film["title"], film["year"], film["count"], film["rating"]),
                         ("Interstellar", "2014", 73, 3.99))

    def test_art_and_groups(self):
        for group in self.data["picks"].values():
            self.assertEqual(len(set(group)), 6)
            self.assertTrue(set(group).issubset(self.movies))
        for movie_id in self.movies:
            self.assertTrue((ART / "films" / f"{movie_id}.webp").is_file())
        for movie_id in self.data["featured"]:
            self.assertTrue((ART / "banners" / f"{movie_id}.webp").is_file())
            film = self.movies[movie_id]
            self.assertIn(film["lead"], film["genres"])

    def test_home_and_offline(self):
        for document, base in ((home(), "/static"), (render_home("app/static"), "app/static")):
            self.assertIn(f'src="{base}/app.js"', document)
            css = "css/base.css" if base == "/static" else "style.css"
            self.assertIn(f'href="{base}/{css}"', document)
            block = re.search(r'<script id="catalog" type="application/json">(.*?)</script>',
                              document, re.S)
            self.assertIsNotNone(block)
            self.assertEqual(json.loads(block.group(1)), self.data)


if __name__ == "__main__":
    unittest.main()

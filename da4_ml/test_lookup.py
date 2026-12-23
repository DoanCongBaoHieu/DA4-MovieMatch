"""Kiểm thử đọc bảng kết quả đầy đủ, chỉ dùng thư viện chuẩn."""
import csv
import unittest
from collections import defaultdict

from .lookup import TABLE, get_similar


class TestLookup(unittest.TestCase):
    def test_toy_story(self):
        row = get_similar(1, 1)[0]
        self.assertEqual(row["similar_movie_id"], 3114)
        self.assertEqual(row["common_raters"], 81)
        self.assertAlmostEqual(row["similarity"], 0.372693, places=5)

    def test_interstellar(self):
        self.assertEqual(get_similar(109487, 1)[0]["similar_movie_id"], 97938)
        self.assertEqual(len(get_similar(109487, 6)), 6)

    def test_sparse_or_unknown(self):
        self.assertEqual(get_similar(164909), [])
        self.assertEqual(get_similar(-1), [])

    def test_limit(self):
        for limit in [0, -1, 21]:
            with self.assertRaises(ValueError):
                get_similar(1, limit)

    def test_complete_dataset(self):
        with (TABLE.parent / "movies_ready.csv").open(encoding="utf-8-sig", newline="") as f:
            counts = {int(r["movie_id"]): int(r["rating_count"]) for r in csv.DictReader(f)}
        self.assertEqual(len(counts), 9742)
        self.assertEqual(sum(counts.values()), 100836)
        self.assertEqual(sum(n == 0 for n in counts.values()), 18)
        targets = defaultdict(set)
        previous = defaultdict(lambda: 1.0)
        with TABLE.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                src, dst = int(row["movie_id"]), int(row["similar_movie_id"])
                score = float(row["similarity"])
                self.assertNotEqual(src, dst)
                self.assertNotIn(dst, targets[src])
                self.assertTrue(3 <= int(row["common_raters"]) <= min(counts[src], counts[dst]))
                self.assertGreaterEqual(counts[dst], 10)
                self.assertTrue(0 < score <= previous[src])
                self.assertEqual(int(row["rank"]), 1 + len(targets[src]))
                self.assertLessEqual(int(row["rank"]), 20)
                targets[src].add(dst)
                previous[src] = score
        self.assertEqual(set(targets), {i for i, n in counts.items() if n >= 10})


if __name__ == "__main__":
    unittest.main()

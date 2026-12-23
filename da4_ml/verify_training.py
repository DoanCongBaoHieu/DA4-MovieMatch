"""Kiểm thử ngoại tuyến. Tách khỏi các kiểm thử web để tránh nhập thư viện ML."""
import unittest
import numpy as np
from .evaluate import split, metrics
from .model import load_data, matrices, similarities
from .lookup import get_similar


class TestTraining(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.movies, cls.ratings = load_data()

    def test_temporal_split(self):
        train, test = split(self.ratings)
        self.assertFalse(set(train.index).intersection(test.index))
        self.assertEqual(len(train) + len(test), len(self.ratings))
        self.assertTrue((train.groupby("userId").timestamp.max() <=
                         test.groupby("userId").timestamp.min()).all())

    def test_metrics(self):
        self.assertEqual(metrics([], {3})["recall@10"], 0)
        self.assertAlmostEqual(metrics([1, 2, 3], {1, 3})["recall@10"], 1.0)
        self.assertAlmostEqual(metrics([1, 2, 3], {1, 3})["precision@10"], 0.2)
        self.assertAlmostEqual(metrics([1, 2], {1, 2})["ndcg@10"], 1.0)

    def test_independent_cosine(self):
        # Đối chiếu bằng phép nhân hai vector trên tập người dùng đầy đủ.
        values, seen, ids = matrices(self.ratings)
        self.assertEqual(values.shape, (2269, 610))
        positions = dict(zip(ids, range(len(ids))))
        checked = 0
        for movie_id in (1, 109487, 79132, 318, 296, 356, 2571, 858, 5618, 1721):
            for row in get_similar(movie_id):
                a, b = positions[movie_id], positions[row["similar_movie_id"]]
                x, y = values[[a, b]].toarray().astype(float)
                common = int(seen[a].multiply(seen[b]).sum())
                cosine = np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y))
                self.assertEqual(common, row["common_raters"])
                self.assertAlmostEqual(row["similarity"], cosine * min(common / 10, 1), delta=2e-6)
                checked += 1
        self.assertEqual(checked, 200)

    def test_rare_movies(self):
        self.assertTrue(similarities(self.ratings.head(5)).empty)


if __name__ == "__main__":
    unittest.main()

import unittest

from app.services.context_picks import candidate_pools, choose_movie, context_weight


class ContextPickTests(unittest.TestCase):
    def test_catalog_diversity_and_family_labels(self):
        pools = candidate_pools('local')
        for context, pool in pools.items():
            with self.subTest(context=context):
                self.assertGreater(len(pool), 20)
                recent = []
                for _ in range(30):
                    movie_id = choose_movie(pool, recent)
                    self.assertNotIn(movie_id, recent[-20:])
                    recent.append(movie_id)

    def test_small_pool_relaxes_oldest_exclusions_first(self):
        self.assertEqual(choose_movie(((1, 1), (2, 1)), [1, 2]), 1)
        self.assertEqual(choose_movie(((2, 1),), [2]), 2)

    def test_family_requires_children_and_excludes_conflicting_genres(self):
        self.assertEqual(context_weight("family", {"Animation", "Adventure"}), 0)
        self.assertEqual(context_weight("family", {"Children", "Horror"}), 0)
        self.assertGreater(context_weight("family", {"Children", "Adventure"}), 0)

import unittest
from unittest.mock import patch

from pydantic import ValidationError
from fastapi import HTTPException

from app.routers.preferences import GroupRequest, PersonalRequest, personal_api
from app.services.preference_service import personal_recommendations
from app.services.group_recommendation_service import group_recommendations
from app.services.movie_service import movie_catalog


class PreferencesTests(unittest.TestCase):
    def test_strict_inputs_and_limits(self):
        for ids in ([], [1, 2, 3, 4, 5, 6], [True], ["1"]):
            with self.subTest(ids=ids), self.assertRaises(ValidationError):
                PersonalRequest(movie_ids=ids)
        for ids in ([1, 1], [999999999]):
            with self.subTest(ids=ids), self.assertRaises(HTTPException) as error:
                personal_api(PersonalRequest(movie_ids=ids))
            self.assertEqual(error.exception.status_code, 422)
        for members in ([[1]], [[1]] * 6, [[1], []]):
            with self.subTest(members=members), self.assertRaises(ValidationError):
                GroupRequest(members=members)
        self.assertEqual(GroupRequest(members=[[1], [1]]).members, [[1], [1]])

    def test_group_ranks_by_min_then_mean_then_movie_id(self):
        def fixture(movie_id, limit):
            scores = {
                1: {10: .95, 11: .55, 12: .55, 13: .55, 14: .55},
                2: {10: .30, 11: .82, 12: .74, 13: .82, 14: .75},
            }[movie_id]
            return [{"similar_movie_id": id_, "similarity": score, "rank": rank, "common_raters": 3}
                    for rank, (id_, score) in enumerate(scores.items(), 1)]

        with patch("app.services.recommendation_service.get_similar", side_effect=fixture):
            result = group_recommendations([[1], [2]])
        self.assertEqual([m["movieId"] for m in result["items"]], [11, 13, 14, 12, 10])

    def test_real_personal_examples(self):
        toy = personal_recommendations([1])
        self.assertEqual(toy["items"][0]["movieId"], 3114)
        space = personal_recommendations([109487, 79132])
        self.assertEqual(len(space["items"]), 20)
        self.assertFalse({109487, 79132} & {m["movieId"] for m in space["items"]})
        self.assertTrue(any(len(m["from_movie_ids"]) == 2 for m in space["items"]))
        jazz = personal_recommendations([164909])
        self.assertEqual(jazz["source"], "genre_fallback")
        self.assertNotIn("score", jazz["items"][0])
        self.assertEqual(personal_recommendations([1, 164909])["missing_movie_ids"], [164909])

    def test_real_group_examples(self):
        for members, expected in (
            ([[1], [6377]], {"The Incredibles", "Toy Story 3", "Monsters, Inc.", "Mary Poppins"}),
            ([[109487], [79132]], {"Gran Torino", "The Prestige"}),
        ):
            self.assertEqual({m["title"] for m in group_recommendations(members)["items"]}, expected)
        result = group_recommendations([[1], [109487]])
        self.assertEqual(result["items"], [])
        self.assertEqual(len(result["nominees"]), 4)
        self.assertEqual(len({m["movieId"] for m in result["nominees"]}), 4)

    def test_shared_input_and_missing_members(self):
        shared = group_recommendations([[1], [1]])
        self.assertTrue(shared["items"])
        self.assertEqual(shared["items"][0]["movieId"], 3114)
        for members in ([[1], [164909]], [[164909], [164909]]):
            result = group_recommendations(members)
            self.assertFalse(result["items"])
            self.assertTrue(result["members"][-1]["missing_movie_ids"])
            self.assertTrue(any(m["source"] == "genre_fallback" for m in result["nominees"]))
            self.assertNotIn(164909, {m["movieId"] for m in result["nominees"]})

    def test_group_intersection_is_not_cut_to_personal_top_twenty(self):
        popular = [id_ for id_ in movie_catalog() if id_ not in {1, 2, 3, 260}][:20]

        def fixture(movie_id, limit):
            entries = {1: popular, 2: [260], 3: [260]}[movie_id]
            return [{"similar_movie_id": id_, "similarity": 0.1 if id_ == 260 else 0.9,
                     "rank": rank, "common_raters": 3} for rank, id_ in enumerate(entries, 1)]

        with patch("app.services.recommendation_service.get_similar", side_effect=fixture):
            self.assertEqual(group_recommendations([[1, 2], [3]])["items"][0]["movieId"], 260)

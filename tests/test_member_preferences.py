import unittest
from unittest.mock import patch

from app.services.member_preference_service import personalized, automatic_inputs


class MemberPreferencesTests(unittest.TestCase):
    def test_auto_prefers_rating_then_unrated_favorites_and_excludes_low_rated(self):
        activities = [
            {"movie_id": 1, "rating": 5, "activity": 1},
            {"movie_id": 2, "rating": 5, "activity": 2},
            {"movie_id": 3, "rating": 4, "activity": 3},
            {"movie_id": 4, "rating": None, "activity": 4},
            {"movie_id": 5, "rating": 3.5, "activity": 5},
            {"movie_id": 6, "rating": None, "activity": 6},
            {"movie_id": 7, "rating": None, "activity": 7},
        ]
        self.assertEqual([a["movie_id"] for a in automatic_inputs(activities)], [2,1,3,7,6])

    def test_new_member_has_no_invented_results(self):
        with patch("app.services.member_preference_service.preference_snapshot",
                   return_value={"mode":"auto","manual":[],"activities":[],"excluded":set()}):
            self.assertEqual(personalized(1)["items"], [])

    def test_all_candidates_excluded_stays_empty_without_fallback(self):
        from app.services.movie_service import movie_catalog
        from app.services.preference_service import personal_recommendations
        result = personal_recommendations([1], exclude=set(movie_catalog()))
        self.assertEqual(result["source"], "collaborative")
        self.assertEqual(result["items"], [])

    def test_manual_seed_order_and_real_fallback_explanation(self):
        state = {"mode":"manual", "manual":[164909], "activities":[], "excluded":set()}
        with patch("app.services.member_preference_service.preference_snapshot", return_value=state):
            data = personalized(3)
        self.assertEqual(data["source"], "genre_fallback")
        self.assertEqual(data["inputs"][0]["movieId"], 164909)
        self.assertTrue(all(m["from_movie_ids"] == [164909] and "score" not in m for m in data["items"]))

"""Chọn phim làm đầu vào gợi ý theo gu tài khoản."""
from collections import Counter

from app.repositories.preference_repository import preference_snapshot
from app.services.movie_service import movies_by_ids
from app.services.preference_service import personal_recommendations


def automatic_inputs(activities):
    eligible = [row for row in activities if row["rating"] is None or row["rating"] >= 4]
    return sorted(eligible, key=lambda row: (-(row["rating"] or 0),
                  -_activity(row["activity"]), row["movie_id"]))[:5]


def _activity(value):
    if isinstance(value, str):
        from datetime import datetime
        return datetime.fromisoformat(value).timestamp()
    return float(value)


def personalized(user_id):
    state = preference_snapshot(user_id)
    selected = automatic_inputs(state["activities"]) if state["mode"] == "auto" else [
        {"movie_id": id_, "rating": None} for id_ in state["manual"]]
    seed_ids = [row["movie_id"] for row in selected]
    catalog = movies_by_ids([*seed_ids, *state["manual"]])
    seeds = [catalog[id_] for id_ in seed_ids if id_ in catalog]
    inputs = []
    for movie, activity in zip(seeds, selected):
        reason = ("Bạn đã đánh giá " + str(activity["rating"]).replace(".", ",") + " sao."
                  if activity["rating"] is not None else "Bạn đã thêm vào yêu thích.") if state["mode"] == "auto" else "Bạn tự chọn phim này."
        inputs.append({**movie, "reason": reason})
    result = personal_recommendations(seed_ids, {movie["movieId"]:movie for movie in seeds},
                                      exclude=state["excluded"]) if seeds else {
        "source": "collaborative", "items": [], "missing_movie_ids": [], "model_unavailable": False}
    genres = Counter(genre for movie in seeds for genre in movie["genres"])
    return {**result, "mode": state["mode"], "inputs": inputs,
            "manual": [catalog[id_] for id_ in state["manual"] if id_ in catalog],
            "genres": [genre for genre, _ in genres.most_common(5)]}

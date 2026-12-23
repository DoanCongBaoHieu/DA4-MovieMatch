"""Tổng hợp láng giềng có sẵn cho nhiều phim yêu thích."""
from collections import defaultdict

from app.services.movie_service import movies_by_ids, related_movies_batch
from app.services.recommendation_service import MAX_RECOMMENDATIONS, recommend_many


def collect_candidates(movie_ids, excluded, results):
    candidates = {}
    missing = []
    unavailable = False
    for movie_id in movie_ids:
        result = results[movie_id]
        if result["source"] != "collaborative":
            missing.append(movie_id)
            unavailable |= result["source"] == "unavailable"
            continue
        for item in result["items"]:
            candidate_id = item["movieId"]
            if candidate_id not in excluded:
                candidates.setdefault(candidate_id, {})[movie_id] = item["similarity"]
    return candidates, missing, unavailable


def genre_candidates(movie_ids, related):
    catalog = {}
    matches = defaultdict(list)
    for movie_id in movie_ids:
        for item in related[movie_id]:
            catalog[item["movieId"]] = item
            matches[item["movieId"]].append(movie_id)
    order = sorted(matches, key=lambda id_: (-len(matches[id_]), -catalog[id_]["rating_count"], id_))
    return [{**catalog[id_], "from_movie_ids": matches[id_]} for id_ in order]


def candidate_movies(results):
    return {item["movieId"]: item for result in results.values() for item in result["items"]}


def strip_neighbor_fields(movie):
    return {key: value for key, value in movie.items() if key not in {"similarity", "rank", "common_raters"}}


def personal_candidates(candidates, catalog):
    scores = {id_: round(sum(parts.values()), 12) for id_, parts in candidates.items()}
    order = sorted(candidates, key=lambda id_: (-scores[id_], -len(candidates[id_]), id_))
    return [{**strip_neighbor_fields(catalog[id_]), "score": scores[id_], "from_movie_ids": list(candidates[id_])} for id_ in order]


def personal_recommendations(movie_ids, seeds=None, *, exclude=()):
    seeds = movies_by_ids(movie_ids) if seeds is None else seeds
    excluded = set(movie_ids) | set(exclude)
    results = recommend_many(seeds.values(), fallback=False)
    candidates, missing, unavailable = collect_candidates(movie_ids, excluded, results)
    if candidates:
        source, items = "collaborative", personal_candidates(candidates, candidate_movies(results))
    elif len(missing) == len(movie_ids):
        source = "genre_fallback"
        items = genre_candidates(movie_ids, related_movies_batch(seeds.values(), MAX_RECOMMENDATIONS, exclude=excluded))
    else:
        source, items = "collaborative", []
    return {"source": source, "items": items[:MAX_RECOMMENDATIONS],
            "missing_movie_ids": missing, "model_unavailable": unavailable}

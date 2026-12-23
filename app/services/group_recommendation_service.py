"""Xếp phim chung theo thành viên có điểm thấp nhất, rồi đến trung bình."""
from statistics import mean

from app.services.movie_service import movies_by_ids, related_movies_batch
from app.services.preference_service import (
    candidate_movies, collect_candidates, genre_candidates, personal_candidates, strip_neighbor_fields,
)
from app.services.recommendation_service import MAX_RECOMMENDATIONS, recommend_many


def common_movies(pools, catalog):
    common_ids = set.intersection(*(set(pool) for pool in pools))
    results = []
    for id_ in common_ids:
        contributions = [pool[id_] for pool in pools]
        best_scores = [max(parts.values()) for parts in contributions]
        results.append({
            **strip_neighbor_fields(catalog[id_]),
            "min_score": min(best_scores),
            "mean_score": round(mean(best_scores), 12),
            "contributions": [
                [movie_id for movie_id, score in parts.items() if score == best]
                for parts, best in zip(contributions, best_scores)
            ],
        })
    results.sort(key=lambda movie: (-movie["min_score"], -movie["mean_score"], movie["movieId"]))
    return results[:MAX_RECOMMENDATIONS]


def balanced_nominees(lists):
    # Mỗi lượt lấy một phim cho mỗi người trước khi xét đề cử thứ hai.
    queues = [iter(items) for _, items in lists]
    winners = {}
    for _ in range(2):
        for index, queue in enumerate(queues):
            source = lists[index][0]
            for item in queue:
                id_ = item["movieId"]
                if id_ in winners:
                    continue
                winners[id_] = {**item, "source": source, "member_indexes": [index]}
                break
    return list(winners.values())


def group_recommendations(members, seeds=None):
    excluded = {id_ for movies in members for id_ in movies}
    seeds = movies_by_ids(excluded) if seeds is None else seeds
    model = recommend_many(seeds.values(), fallback=False)
    catalog = candidate_movies(model)
    pools, statuses = [], []
    for movies in members:
        candidates, missing, unavailable = collect_candidates(movies, excluded, model)
        pools.append(candidates)
        statuses.append({"missing_movie_ids": missing, "model_unavailable": unavailable})
    items = common_movies(pools, catalog)
    nominees = []
    if not items:
        lists = []
        fallback = [len(status["missing_movie_ids"]) == len(movies) for movies, status in zip(members, statuses)]
        fallback_ids = {id_ for movies, use_genre in zip(members, fallback) if use_genre for id_ in movies}
        related = related_movies_batch([seeds[id_] for id_ in fallback_ids], MAX_RECOMMENDATIONS, exclude=excluded) if fallback_ids else {}
        for movies, pool, use_genre in zip(members, pools, fallback):
            if not use_genre:
                lists.append(("collaborative", personal_candidates(pool, catalog)))
            else:
                lists.append(("genre_fallback", genre_candidates(movies, related)))
        nominees = balanced_nominees(lists)
    return {"items": items, "nominees": nominees, "members": statuses}

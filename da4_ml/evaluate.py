"""Đánh giá xếp hạng theo thứ tự thời gian của từng người. Không dùng bảng toàn bộ."""
from collections import defaultdict
import json
from math import log2

import pandas as pd

from .model import OUTPUT, MIN_RATINGS_PER_MOVIE, load_data, similarities

K = 10
POSITIVE = 4.0
SEEDS = 5


def split(ratings):
    ordered = ratings.sort_values(["userId", "timestamp", "movieId"])
    groups = ordered.groupby("userId")
    in_train = groups.cumcount() < (groups.movieId.transform("size") * 4 // 5)
    return ordered.loc[in_train], ordered.loc[~in_train]


def metrics(ranked, relevant):
    hits = [int(mid in relevant) for mid in ranked[:K]]
    dcg = sum(h / log2(rank + 2) for rank, h in enumerate(hits))
    ideal = sum(1 / log2(i + 2) for i in range(min(K, len(relevant))))
    return {"precision@10": sum(hits) / K, "recall@10": sum(hits) / len(relevant),
            "hit_rate@10": int(any(hits)), "ndcg@10": dcg / ideal}


def evaluate(ratings):
    train, test = split(ratings)
    pairs = similarities(train)
    graph = defaultdict(list)
    for row in pairs.itertuples(index=False):
        graph[row.movie_id].append((row.similar_movie_id, row.similarity))
    counts = train.movieId.value_counts().to_dict()
    popular = sorted((i for i, n in counts.items() if n >= MIN_RATINGS_PER_MOVIE),
                     key=lambda i: (-counts[i], i))
    positives = test.loc[test.rating >= POSITIVE].groupby("userId").movieId.agg(set).to_dict()
    comparison = {"adjusted_cosine": [], "popularity": []}
    no_candidates = 0
    for uid, profile in train.groupby("userId"):
        relevant = positives.get(uid, set())
        if not relevant:
            continue
        seen = set(profile.movieId)
        recent = profile.loc[profile.rating >= POSITIVE, "movieId"].tail(SEEDS)
        scores = defaultdict(float)
        for src in recent:
            for dst, similarity in graph[src]:
                if dst not in seen:
                    scores[dst] += similarity
        ranked = sorted(scores, key=lambda i: (-scores[i], i))[:K]
        if not ranked:
            no_candidates += 1
        baseline = [i for i in popular if i not in seen][:K]
        comparison["adjusted_cosine"].append(metrics(ranked, relevant))
        comparison["popularity"].append(metrics(baseline, relevant))

    return {
        "train_rows": len(train), "test_rows": len(test),
        "evaluated_users": len(positives), "test_users_without_positive": int(test.userId.nunique()) - len(positives),
        "evaluated_users_without_candidates": no_candidates,
        "positive_threshold": POSITIVE, "recent_liked_seeds": SEEDS,
        "train_eligible_movies": len(popular),
        "scores": {name: pd.DataFrame(items).mean().round(6).to_dict()
                   for name, items in comparison.items()},
    }


if __name__ == "__main__":
    _, ratings = load_data()
    result = json.dumps(evaluate(ratings), indent=2)
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / "evaluation.json").write_text(result + "\n", encoding="utf-8")
    print(result)

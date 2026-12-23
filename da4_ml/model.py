"""Tính láng giềng giữa các phim bằng lọc cộng tác."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.neighbors import NearestNeighbors

MIN_RATINGS_PER_MOVIE = 10
MIN_COMMON_RATERS = 3
SIGNIFICANCE_THRESHOLD = 10
CANDIDATE_K = 60
FINAL_K = 20
COLUMNS = ["movie_id", "similar_movie_id", "similarity", "common_raters", "rank"]
PACKAGE = Path(__file__).resolve().parent
SOURCE = PACKAGE.parent / "data" / "ml-latest-small"
OUTPUT = PACKAGE / "output"


def load_data(source=SOURCE):
    movies = pd.read_csv(source / "movies.csv", usecols=["movieId", "title", "genres"])
    ratings = pd.read_csv(source / "ratings.csv",
                          usecols=["movieId", "userId", "rating", "timestamp"],
                          dtype={"rating": "float32"})
    if movies.movieId.duplicated().any() or ratings.duplicated(["userId", "movieId"]).any():
        raise ValueError("Duplicate movie or duplicate rating for a user/movie pair")
    if not ratings.movieId.isin(movies.movieId).all():
        raise ValueError("Unknown movie in ratings.csv")
    if ratings.isna().any().any() or not ratings.rating.isin(np.arange(0.5, 5.1, 0.5)).all():
        raise ValueError("Missing fields or invalid rating")
    return movies, ratings


def movie_table(movies, ratings):
    stats = ratings.groupby("movieId").rating.agg(average_rating="mean", rating_count="size")
    result = movies.join(stats, on="movieId")
    result["average_rating"] = result.average_rating.fillna(0).round(4)
    result["rating_count"] = result.rating_count.fillna(0).astype("int32")
    return result.rename(columns={"movieId": "movie_id"})[
        ["movie_id", "title", "genres", "average_rating", "rating_count"]]


def matrices(ratings):
    counts = ratings.groupby("movieId").size()
    valid = counts[counts >= MIN_RATINGS_PER_MOVIE].index
    subset = ratings.loc[ratings.movieId.isin(valid)]
    # Tính trung bình theo người sau khi lọc phim, đúng thứ tự của tài liệu.
    centered = subset.rating - subset.groupby("userId").rating.transform("mean")
    i, ids = pd.factorize(subset.movieId, sort=True)
    u, users = pd.factorize(subset.userId, sort=True)
    shape = (len(ids), len(users))
    values = csr_matrix((centered.to_numpy(dtype=np.float32), (i, u)), shape=shape)
    # Một rating đúng bằng trung bình vẫn là một lượt đánh giá.
    seen = csr_matrix((np.ones(len(i), dtype=np.int32), (i, u)), shape=shape)
    return values, seen, np.asarray(ids, dtype=np.int32)


def similarities(ratings):
    values, seen, ids = matrices(ratings)
    if len(ids) < 2:
        return pd.DataFrame(columns=COLUMNS)
    knn = NearestNeighbors(metric="cosine", algorithm="brute",
                           n_neighbors=min(CANDIDATE_K + 1, len(ids)), n_jobs=1)
    knn.fit(values)
    rows = []
    # Tính theo lô để không giữ ma trận vuông của toàn bộ danh mục.
    for start in range(0, len(ids), 128):
        stop = min(start + 128, len(ids))
        distances, neighbors = knn.kneighbors(values[start:stop])
        overlap = (seen[start:stop] @ seen.T).toarray()
        for local, (dists, targets) in enumerate(zip(distances, neighbors)):
            src = int(ids[start + local])
            candidates = []
            for distance, index in zip(dists, targets):
                dst = int(ids[index])
                common = int(overlap[local, index])
                raw = 1.0 - float(distance)
                if src == dst or common < MIN_COMMON_RATERS or not np.isfinite(raw) or raw <= 0:
                    continue
                score = raw * min(common / SIGNIFICANCE_THRESHOLD, 1.0)
                if round(score, 6) > 0:
                    candidates.append((dst, score, common))
            candidates.sort(key=lambda x: (-x[1], -x[2], x[0]))
            for rank, (dst, score, common) in enumerate(candidates[:FINAL_K], 1):
                rows.append((src, dst, round(score, 6), common, rank))
    return pd.DataFrame(rows, columns=COLUMNS)

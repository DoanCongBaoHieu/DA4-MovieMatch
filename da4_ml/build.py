"""Chạy ở thư mục duan4 với python -m da4_ml.build"""
import hashlib
import json
import platform
from importlib.metadata import version

from .model import (CANDIDATE_K, FINAL_K, MIN_COMMON_RATERS, MIN_RATINGS_PER_MOVIE,
                    SIGNIFICANCE_THRESHOLD, OUTPUT, SOURCE, load_data, movie_table, similarities)


def main():
    movies, ratings = load_data()
    summary = movie_table(movies, ratings)
    links = similarities(ratings)
    counts = links.groupby("movie_id").size()
    eligible = int((summary.rating_count >= MIN_RATINGS_PER_MOVIE).sum())
    OUTPUT.mkdir(exist_ok=True)
    summary.to_csv(OUTPUT / "movies_ready.csv", index=False, lineterminator="\n")
    links.to_csv(OUTPUT / "similarities_ready.csv", index=False, lineterminator="\n")
    info = {
        "python": platform.python_version(),
        "packages": {key: version(key) for key in ["numpy", "pandas", "scipy", "scikit-learn"]},
        "source_sha256": {name: hashlib.sha256((SOURCE / name).read_bytes()).hexdigest()
                          for name in ["ratings.csv", "movies.csv"]},
        "parameters": {"min_ratings": MIN_RATINGS_PER_MOVIE, "min_common": MIN_COMMON_RATERS,
                       "threshold": SIGNIFICANCE_THRESHOLD, "candidates": CANDIDATE_K,
                       "final_k": FINAL_K},
        "movies": len(summary), "ratings": len(ratings), "users": int(ratings.userId.nunique()),
        "eligible_movies": eligible, "directed_pairs": len(links),
        "movies_with_neighbors": len(counts), "movies_with_20_neighbors": int((counts == 20).sum()),
        "movies_without_neighbors": len(summary) - len(counts),
    }
    output = json.dumps(info, indent=2)
    (OUTPUT / "build.json").write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()

"""Bốc phim theo hoàn cảnh, độc lập với hệ gợi ý MovieLens."""
from functools import lru_cache
from math import log1p
from random import choices
from threading import Lock
from time import monotonic

from app.database import active_source
from app.repositories.movie_repository import context_movie_rows
from app.services.movie_service import movie_by_id, movie_catalog

CONTEXTS = ("solo", "date", "friends", "family")
RECENT_LIMIT = 20
_cache_lock = Lock()


def context_weight(context, genres):
    if context == "solo":
        return 1
    if context == "date":
        return max(5 if "Romance" in genres else 0, 3 if genres & {"Musical", "Comedy"} else 0,
                   1 if "Drama" in genres and not genres & {"Horror", "War", "Crime", "Thriller"} else 0)
    if context == "friends":
        return len(genres & {"Action", "Adventure", "Comedy", "Horror", "Thriller", "Sci-Fi"})
    if "Children" in genres and not genres & {"Horror", "Thriller", "War", "Crime", "Film-Noir"}:
        return 2 if genres & {"Animation", "Adventure"} else 1
    return 0


@lru_cache(maxsize=4)
def _candidate_pools(source, window):
    rows = context_movie_rows() if source == "postgres" else (
        (m["movieId"], "|".join(m["genre_keys"]), m["average_rating"], m["rating_count"])
        for m in movie_catalog().values()
    )
    pools = {context: [] for context in CONTEXTS}
    for movie_id, labels, rating, count in rows:
        genres = set(labels.split("|"))
        # Co điểm ít lượt về 3 sao; trọng số không bằng 0 để phim ít người biết vẫn có cơ hội.
        quality = ((rating or 3) * count + 30) / (count + 10)
        weight = (quality / 3) ** 2 * (1 + log1p(count) / 4)
        for context in CONTEXTS:
            if fit := context_weight(context, genres):
                pools[context].append((movie_id, weight * fit))
    return {context: tuple(pool) for context, pool in pools.items()}


def candidate_pools(source):
    with _cache_lock:
        return _candidate_pools(source, int(monotonic() // 900))


def choose_movie(pool, recent):
    recent = recent[-RECENT_LIMIT:]
    excluded = set(recent)
    available = [(id_, weight) for id_, weight in pool if id_ not in excluded]
    if not available:
        if not pool:
            return None
        age = {id_: index for index, id_ in enumerate(recent)}
        return min(pool, key=lambda row: age[row[0]])[0]
    ids, weights = zip(*available)
    return choices(ids, weights, k=1)[0]


def pick_movie(context, recent):
    movie_id = choose_movie(candidate_pools(active_source())[context], recent)
    return movie_by_id(movie_id) if movie_id is not None else None

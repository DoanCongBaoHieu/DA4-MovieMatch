"""Đọc bảng gợi ý đã tính sẵn, nối kết quả với danh mục MovieLens."""
import csv
import logging
from threading import Lock
from time import monotonic

from da4_ml.lookup import get_similar

from app.database import active_source
from app.repositories.recommendation_repository import postgres_neighbors
from app.services.movie_service import movie_view, movies_by_ids, related_movies_batch

MAX_RECOMMENDATIONS = 20
_logger = logging.getLogger(__name__)
_lookup_lock = Lock()
_retry_at = 0.0


def _local_neighbors(ids):
    global _retry_at
    # Tuần tự hóa lần nạp đầu tiên và không đọc lại tệp lỗi ở mọi request.
    with _lookup_lock:
        if monotonic() < _retry_at:
            return None
        try:
            return {id_: get_similar(id_, limit=MAX_RECOMMENDATIONS) for id_ in ids}
        except (OSError, ValueError, KeyError, csv.Error) as error:
            _retry_at = monotonic() + 30
            _logger.warning(
                "Không đọc được da4_ml/output/similarities_ready.csv (%s). Kiểm tra tệp kết quả; "
                "dịch vụ sẽ thử lại sau 30 giây.", type(error).__name__,
            )
            return None


def recommend(movie, limit=MAX_RECOMMENDATIONS):
    return recommend_many([movie], limit)[movie["movieId"]]


def recommend_many(movies, limit=MAX_RECOMMENDATIONS, *, fallback=True):
    if not 1 <= limit <= MAX_RECOMMENDATIONS:
        raise ValueError("limit must be between 1 and 20")
    seeds = {movie["movieId"]: movie for movie in movies}
    if active_source() == "postgres":
        neighbors, rows = postgres_neighbors(list(seeds))
        catalog = {id_: movie_view(row) for id_, row in rows.items()}
    else:
        neighbors = _local_neighbors(list(seeds))
        if neighbors is None:
            return {id_: {"movie_id": id_, "source": "unavailable", "items": []} for id_ in seeds}
        catalog = movies_by_ids(row["similar_movie_id"] for rows in neighbors.values() for row in rows)
    items = {id_: _movie_items(neighbors.get(id_, ()), catalog, id_, limit) for id_ in seeds}
    missing = [seeds[id_] for id_, entries in items.items() if not entries]
    fallback_items = related_movies_batch(missing, limit) if missing and fallback else {}
    return {
        id_: {"movie_id": id_, "source": "collaborative" if entries else "genre_fallback",
              "items": entries or fallback_items.get(id_, [])}
        for id_, entries in items.items()
    }


def _movie_items(neighbors, catalog, movie_id, limit):
    items = []
    seen = {movie_id}
    for row in neighbors:
        candidate_id = row["similar_movie_id"]
        if candidate_id in seen or candidate_id not in catalog:
            continue
        seen.add(candidate_id)
        items.append({**catalog[candidate_id], "similarity": row["similarity"],
                      "common_raters": row["common_raters"], "rank": row["rank"]})
        if len(items) == limit:
            break
    return items


def recommendation_label(source):
    return {
        "collaborative": "Phim tương tự",
        "genre_fallback": "Phim cùng thể loại",
        "unavailable": "Gợi ý chưa khả dụng",
    }[source]

"""Nguồn dữ liệu MovieLens dùng chung cho API và giao diện."""
from collections import Counter
from functools import cache
from threading import Lock
from time import monotonic

from app.catalog import ART, GENRES, LANDSCAPE, SPOTLIGHT, display_title, rows
from app.database import DataSourceError, active_source
from app.repositories import movie_repository as postgres
from app.services.cache_service import TTLCache

_load_lock = Lock()
_tmdb_links = TTLCache(512, monotonic)
_tmdb_link_locks = tuple(Lock() for _ in range(16))


def movie_catalog():
    """Danh mục local dùng cho chế độ CSV và bản xuất offline."""
    with _load_lock:
        return _load_catalog()


@cache
def _load_catalog():
    links = {int(row["movieId"]): row for row in rows("links.csv")}
    counts, totals = Counter(), Counter()
    for row in rows("ratings.csv"):
        movie_id = int(row["movieId"])
        counts[movie_id] += 1
        totals[movie_id] += float(row["rating"])

    movies = {}
    for row in rows("movies.csv"):
        movie_id = int(row["movieId"])
        title, year = display_title(row["title"])
        link = links.get(movie_id, {})
        count = counts[movie_id]
        movies[movie_id] = movie_view({
            "movie_id": movie_id, "title": title, "release_year": int(year) if year else None, "genres": row["genres"],
            "average_rating": totals[movie_id] / count if count else None, "rating_count": count,
            "tmdb_id": int(link["tmdbId"]) if link.get("tmdbId") else None, "imdb_id": link.get("imdbId") or None,
        })
    return movies


@cache
def poster_ids():
    return frozenset(int(path.stem) for path in (ART / "films").glob("*.webp"))


def movie_view(row):
    movie_id = row["movie_id"]
    genre_keys = [key for key in row["genres"].split("|") if key in GENRES]
    lead, summary = SPOTLIGHT.get(movie_id, ("", ""))
    return {
        "movieId": movie_id, "title": row["title"], "year": row["release_year"],
        "genre_keys": genre_keys, "genres": [GENRES[key] for key in genre_keys],
        "average_rating": row["average_rating"], "rating_count": row["rating_count"],
        "tmdbId": row["tmdb_id"], "imdbId": row["imdb_id"],
        "poster": f"/static/images/films/{movie_id}.webp" if movie_id in poster_ids() else None,
        "wide": movie_id in LANDSCAPE, "lead": GENRES.get(lead), "summary": summary,
    }


def movies_by_ids(ids):
    ids = list(dict.fromkeys(id_ for id_ in ids if type(id_) is int and 0 < id_ <= 2147483647))
    if active_source() == "postgres":
        return {row["movie_id"]: movie_view(row) for row in postgres.movie_rows(ids)}
    catalog = movie_catalog()
    return {id_: catalog[id_] for id_ in ids if id_ in catalog}


def movie_by_id(movie_id):
    movie = movies_by_ids([movie_id]).get(movie_id)
    if movie is not None:
        _tmdb_links.set((active_source(), movie_id), (movie["tmdbId"],), 300)
    return movie


def tmdb_link_for(movie_id):
    """Trả tuple cho phim có thật, kể cả khi TMDB ID không tồn tại."""
    key = (active_source(), movie_id)
    link = _tmdb_links.get(key)
    if link is not None:
        return link
    with _tmdb_link_locks[movie_id % len(_tmdb_link_locks)]:
        link = _tmdb_links.get(key)
        if link is None:
            movie = movie_by_id(movie_id)
            return (movie["tmdbId"],) if movie is not None else None
        return link


def total_movies():
    return postgres.movie_count() if active_source() == "postgres" else len(movie_catalog())


def home_movies():
    rows = postgres.home_rows(sorted(poster_ids()))
    if not rows:
        raise DataSourceError("PostgreSQL chưa có danh mục trình diễn.")
    return [movie_view(row) for row in rows], {
        row["movie_id"] for row in rows if row["has_neighbors"]
    }, rows[0]["catalog_size"]


def check_ready():
    source = active_source()
    if source == "postgres":
        postgres.check_ready()
    else:
        try:
            if not movie_catalog():
                raise DataSourceError("Nguồn local chưa có dữ liệu.")
        except (OSError, ValueError, KeyError):
            raise DataSourceError("Nguồn local không đọc được.") from None
    return source


@cache
def _local_filters():
    movies = movie_catalog().values()
    years = sorted({movie["year"] for movie in movies if movie["year"] is not None}, reverse=True)
    keys = {key for movie in movies for key in movie["genre_keys"]}
    return years, keys


@cache
def _postgres_filters():
    return postgres.available_filters()


def filter_options():
    years, keys = _postgres_filters() if active_source() == "postgres" else _local_filters()
    genres = sorted(((key, GENRES[key]) for key in keys if key in GENRES), key=lambda pair: pair[1].casefold())
    return {"genres": genres, "years": years, "first_year": years[-1] if years else 0,
            "last_year": years[0] if years else 0}


@cache
def _genre_sets():
    return {id_: frozenset(movie["genre_keys"]) for id_, movie in movie_catalog().items()}


def related_movies(movie, limit=6, *, exclude=()):
    return related_movies_batch([movie], limit, exclude=exclude)[movie["movieId"]]


def related_movies_batch(movies, limit, *, exclude=()):
    grouped = {movie["movieId"]: [] for movie in movies}
    if active_source() == "postgres":
        for row in postgres.related_rows(list(grouped), list(exclude), limit):
            grouped[row["source_id"]].append(movie_view(row))
        return grouped
    return {movie["movieId"]: _local_related(movie, limit, exclude) for movie in movies}


def _local_related(movie, limit, exclude):
    genres = set(movie["genre_keys"])
    if not genres:
        return []
    movies = movie_catalog()
    matches = []
    excluded = set(exclude) | {movie["movieId"]}
    for id_, candidate in _genre_sets().items():
        overlap = len(genres & candidate)
        if overlap and id_ not in excluded:
            matches.append((-overlap, -movies[id_]["rating_count"], id_))
    matches.sort()
    return [movies[id_] for _, _, id_ in matches[:limit]]

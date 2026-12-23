"""Tìm, lọc và phân trang trên danh mục đã nạp."""
import math
from functools import cache

from app.catalog import normalize_title as normalize

from app.database import active_source
from app.repositories.movie_repository import quick_rows, search_rows
from app.services.movie_service import filter_options, movie_catalog, movie_view

PAGE_SIZE = 24
MAX_PAGE_SIZE = 48
SORTS = {
    "relevance": "Liên quan nhất", "popular": "Phổ biến nhất",
    "rating": "Điểm cao nhất", "newest": "Năm mới nhất", "oldest": "Năm cũ nhất",
    "az": "Tên A–Z", "za": "Tên Z–A",
}
RATINGS = (3.0, 3.5, 4.0, 4.5)
VOTES = (10, 50, 100, 200)


def default_sort(query):
    return "relevance" if query else "popular"


def number(value, cast=int):
    if len(str(value)) > 16:
        return None
    try:
        return cast(value)
    except (ValueError, TypeError):
        return None


def search_filters(params):
    options = filter_options()
    allowed_genres = dict(options["genres"])
    genres = params.get("genre", [])
    if isinstance(genres, str):
        genres = [genres]
    genres = [key for key in allowed_genres if key in genres]
    query = " ".join(str(params.get("q") or "")[:160].split())
    sort = params.get("sort")
    if sort not in SORTS or (sort == "relevance" and not query):
        sort = default_sort(query)
    start, end = (number(params.get(key)) for key in ("year_from", "year_to"))
    years = set(options["years"])
    exact = number(params.get("year"))
    if exact in years:
        start = end = exact
    else:
        start = start if start in years else None
        end = end if end in years else None
    if start is not None and end is not None and start > end:
        start, end = end, start
    rating = number(params.get("min_rating"), float)
    votes = number(params.get("min_votes"))
    return {"q": query, "genre": genres, "sort": sort, "year_from": start, "year_to": end,
            "min_rating": rating if rating in RATINGS else None, "min_votes": votes if votes in VOTES else None}


@cache
def search_index():
    return [(movie, normalize(movie["title"])) for movie in movie_catalog().values()]


def match_rank(title, year, query):
    if not query:
        return 0
    if query.isdecimal() and len(query) == 4:
        return 0 if query == str(year) else None
    if title == query or f"{title} {year}" == query:
        return 0
    if title.startswith(query):
        return 1
    if query in f"{title} {year or ''}":
        return 2
    return None


def search_movies(params, *, filters=None):
    filters = search_filters(params) if filters is None else filters
    query = normalize(filters["q"])
    size = min(MAX_PAGE_SIZE, max(1, number(params.get("page_size")) or PAGE_SIZE))
    requested_page = max(1, number(params.get("page")) or 1)
    if active_source() == "postgres":
        rows, total, page, pages = search_rows(filters, query, requested_page, size)
        return {"items": [movie_view(row) for row in rows], "total": total, "page": page,
                "page_size": size, "total_pages": pages}
    return _search_local(filters, query, requested_page, size)


def quick_movies(raw_query):
    if not raw_query.strip():
        return []
    if active_source() == "local":
        return search_movies({"q": raw_query, "page_size": 6})["items"]
    query = normalize(" ".join(raw_query[:160].split()))
    return [movie_view(row) for row in quick_rows(query, 6)]


def _search_local(filters, query, requested_page, size):
    genres = set(filters["genre"])
    start, end = filters["year_from"], filters["year_to"]
    rating, votes = filters["min_rating"], filters["min_votes"]
    matches = []
    for movie, title in search_index():
        year = movie["year"]
        rank = match_rank(title, year, query)
        if rank is None or (genres and genres.isdisjoint(movie["genre_keys"])):
            continue
        if start is not None and (year is None or year < start):
            continue
        if end is not None and (year is None or year > end):
            continue
        if rating is not None and (movie["average_rating"] or 0) < rating:
            continue
        if votes is not None and movie["rating_count"] < votes:
            continue
        matches.append((movie, title, rank))
    # Sắp xếp ổn định theo movieId khi tiêu chí chính bằng nhau.
    matches.sort(key=lambda match: match[0]["movieId"])
    sort = filters["sort"]
    order = {
        "relevance": lambda m: (m[2], -m[0]["rating_count"]),
        "popular": lambda m: -m[0]["rating_count"],
        "rating": lambda m: -(m[0]["average_rating"] or 0),
        "newest": lambda m: -(m[0]["year"] or 0),
        "oldest": lambda m: m[0]["year"] or math.inf,
        "az": lambda m: m[1],
        "za": lambda m: m[1],
    }
    matches.sort(key=order[sort], reverse=sort == "za")
    total = len(matches)
    pages = (total + size - 1) // size
    page = min(requested_page, max(1, pages))
    offset = (page - 1) * size
    return {"items": [movie for movie, _, _ in matches[offset:offset + size]], "total": total,
            "page": page, "page_size": size, "total_pages": pages}

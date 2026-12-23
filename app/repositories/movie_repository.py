"""Truy vấn danh mục PostgreSQL, chỉ trả các hàng cần dùng."""
from sqlalchemy import String, Text, case, cast, func, literal, literal_column, select, text
from sqlalchemy.dialects.postgresql import ARRAY, array

from app.database import DataSourceError, database_connection
from app.models.movie import movies
from app.models.movie_similarity import movie_similarities

_columns = movies.c


def movie_rows(ids):
    if not ids:
        return []
    with database_connection() as connection:
        return connection.execute(select(movies).where(_columns.movie_id.in_(ids))).mappings().all()


def movie_count():
    with database_connection() as connection:
        return connection.scalar(select(func.count()).select_from(movies))


def home_rows(ids):
    tally = select(func.count()).select_from(movies.alias("all_movies")).scalar_subquery()
    has_neighbors = select(movie_similarities.c.movie_id).where(
        movie_similarities.c.movie_id == _columns.movie_id).exists()
    query = select(movies, tally.label("catalog_size"), has_neighbors.label("has_neighbors"))
    with database_connection() as connection:
        return connection.execute(query.where(_columns.movie_id.in_(ids))).mappings().all()


def context_movie_rows():
    with database_connection() as connection:
        return connection.execute(select(
            _columns.movie_id, _columns.genres, _columns.average_rating, _columns.rating_count,
        )).all()


def check_ready():
    with database_connection() as connection:
        for table in (movies, movie_similarities):
            if connection.scalar(select(table.c.movie_id).limit(1)) is None:
                raise DataSourceError("Nguồn PostgreSQL chưa có dữ liệu.")


def available_filters():
    with database_connection() as connection:
        years = connection.execute(select(_columns.release_year).where(_columns.release_year.is_not(None))
                                   .distinct().order_by(_columns.release_year.desc())).scalars().all()
        genres = connection.execute(text(
            "SELECT DISTINCT entry FROM movies CROSS JOIN LATERAL unnest(string_to_array(genres, '|')) AS genre(entry)"
        )).scalars().all()
    return years, genres


def search_statements(filters, query):
    predicates = []
    sort = filters["sort"]
    rank = literal(0)
    title = _columns.search_title
    if query:
        if query.isdecimal() and len(query) == 4:
            # Giống tìm kiếm local: năm bốn ký tự phải khớp nguyên văn.
            predicates.append(_columns.release_year == int(query) if query.isascii() else literal(False))
        else:
            combined = title + literal(" ") + func.coalesce(cast(_columns.release_year, String), "")
            predicates.append(func.strpos(combined, query) > 0)
            rank = case((title == query, 0), (combined == query, 0), (func.strpos(title, query) == 1, 1), else_=2)
    if filters["genre"]:
        genre_array = cast(array(filters["genre"]), ARRAY(Text))
        predicates.append(func.string_to_array(_columns.genres, literal_column("'|'")).op("&&")(genre_array))
    for key, column, minimum in (
        ("year_from", _columns.release_year, True), ("year_to", _columns.release_year, False),
        ("min_rating", _columns.average_rating, True), ("min_votes", _columns.rating_count, True),
    ):
        value = filters[key]
        if value is not None:
            predicates.append(column >= value if minimum else column <= value)
    if sort in {"az", "za"}:
        order = (title.desc() if sort == "za" else title, _columns.movie_id)
    else:
        primary = {
            "relevance": (rank, _columns.rating_count.desc()),
            "popular": (_columns.rating_count.desc(),),
            "rating": (_columns.average_rating.desc().nulls_last(),),
            "newest": (_columns.release_year.desc().nulls_last(),),
            "oldest": (_columns.release_year.asc().nulls_last(),),
        }[sort]
        order = (*primary, _columns.movie_id)
    return select(func.count()).select_from(movies).where(*predicates), select(movies).where(*predicates).order_by(*order)


def search_rows(filters, query, requested_page, size):
    count_query, rows_query = search_statements(filters, query)
    with database_connection() as connection:
        total = connection.scalar(count_query)
        pages = (total + size - 1) // size
        page = min(requested_page, max(1, pages))
        rows = connection.execute(rows_query.limit(size).offset((page - 1) * size)).mappings().all()
    return rows, total, page, pages


def quick_rows(query, limit):
    filters = {"sort": "relevance", "genre": [], "year_from": None, "year_to": None,
               "min_rating": None, "min_votes": None}
    _, rows = search_statements(filters, query)
    with database_connection() as connection:
        return connection.execute(rows.limit(limit)).mappings().all()


def related_rows(ids, excluded, limit):
    if not ids:
        return []
    query = text("""
        SELECT seed.movie_id AS source_id, candidate.*
        FROM movies AS seed
        CROSS JOIN LATERAL (
            SELECT m.*, shared.overlap
            FROM movies AS m
            CROSS JOIN LATERAL (
                SELECT count(*) AS overlap
                FROM unnest(string_to_array(seed.genres, '|')) AS genre(name)
                WHERE name <> '(no genres listed)' AND name = ANY(string_to_array(m.genres, '|'))
            ) AS shared
            WHERE shared.overlap > 0 AND m.movie_id <> seed.movie_id
              AND string_to_array(m.genres, '|') && string_to_array(seed.genres, '|')
              AND NOT (m.movie_id = ANY(CAST(:excluded AS integer[])))
            ORDER BY shared.overlap DESC, m.rating_count DESC, m.movie_id
            LIMIT :limit
        ) AS candidate
        WHERE seed.movie_id = ANY(CAST(:ids AS integer[]))
        ORDER BY seed.movie_id, candidate.overlap DESC, candidate.rating_count DESC, candidate.movie_id
    """)
    with database_connection() as connection:
        return connection.execute(query, {"ids": ids, "excluded": excluded, "limit": limit}).mappings().all()

"""Tra cứu láng giềng theo lô, không gọi mô hình huấn luyện."""
from collections import defaultdict

from sqlalchemy import select

from app.database import database_connection
from app.models.movie import movies
from app.models.movie_similarity import movie_similarities


def postgres_neighbors(ids):
    if not ids:
        return {}, {}
    table = movie_similarities.c
    query = (select(movies, table.movie_id.label("source_id"), table.similarity, table.common_raters, table.rank)
             .select_from(movie_similarities.join(movies, table.similar_movie_id == movies.c.movie_id))
             .where(table.movie_id.in_(ids))
             .order_by(table.movie_id, table.rank))
    grouped = defaultdict(list)
    catalog = {}
    with database_connection() as connection:
        for row in connection.execute(query).mappings():
            movie_id = row["movie_id"]
            catalog[movie_id] = row
            grouped[row["source_id"]].append({
                "similar_movie_id": movie_id,
                "similarity": round(row["similarity"], 6),
                "common_raters": row["common_raters"], "rank": row["rank"],
            })
    return grouped, catalog

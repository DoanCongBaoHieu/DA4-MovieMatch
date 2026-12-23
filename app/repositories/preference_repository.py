"""Đọc tín hiệu gu theo lô, không dùng lịch sử hoặc tủ phim."""
from sqlalchemy import BigInteger, Column, Integer, MetaData, String, Table, delete, select, text
from sqlalchemy.dialects.postgresql import insert

from app.database import database_connection
from app.repositories.library_repository import _authorize_write

metadata = MetaData()
preferences = Table("user_preferences", metadata, Column("user_id", BigInteger, primary_key=True),
                    Column("recommendation_mode", String), schema="public")
choices = Table("user_preference_movies", metadata, Column("user_id", BigInteger, primary_key=True),
                Column("movie_id", Integer, primary_key=True), Column("position", Integer), schema="public")


def preference_snapshot(user_id):
    # Một snapshot MVCC để mode, lựa chọn và tín hiệu thuộc cùng thời điểm.
    query = text("""
        SELECT
          coalesce((SELECT recommendation_mode FROM public.user_preferences WHERE user_id=:id), 'auto') AS mode,
          coalesce((SELECT jsonb_agg(movie_id ORDER BY position) FROM public.user_preference_movies WHERE user_id=:id), '[]') AS manual,
          coalesce((SELECT jsonb_agg(signal) FROM (
            SELECT coalesce(r.movie_id,f.movie_id) AS movie_id, r.rating,
              greatest(r.updated_at,f.created_at) AS activity
            FROM (SELECT * FROM public.user_ratings WHERE user_id=:id) r
            FULL JOIN (SELECT * FROM public.user_favorites WHERE user_id=:id) f USING (movie_id)
          ) signal), '[]') AS activities
    """)
    with database_connection() as connection:
        result = dict(connection.execute(query, {"id": user_id}).mappings().one())
    result["excluded"] = {row["movie_id"] for row in result["activities"]}
    return result


def save_preferences(user_id, token_hash, mode, ids):
    with database_connection() as connection, connection.begin():
        _authorize_write(connection, user_id, token_hash)
        if mode == "manual":
            from app.models.movie import movies
            if len(connection.execute(select(movies.c.movie_id).where(movies.c.movie_id.in_(ids))).all()) != len(ids):
                return False
        statement = insert(preferences).values(user_id=user_id, recommendation_mode=mode)
        connection.execute(statement.on_conflict_do_update(index_elements=[preferences.c.user_id], set_={
            "recommendation_mode": mode,
        }))
        connection.execute(text("UPDATE public.user_preferences SET updated_at=clock_timestamp() WHERE user_id=:id"), {"id": user_id})
        if mode == "manual":
            connection.execute(delete(choices).where(choices.c.user_id == user_id))
            connection.execute(insert(choices), [{"user_id": user_id, "movie_id": movie_id, "position": i}
                                                for i, movie_id in enumerate(ids, 1)])
    return True

"""Thư viện thành viên: mọi truy vấn đều giới hạn theo user_id của phiên."""
from sqlalchemy import BigInteger, Column, DateTime, Integer, MetaData, Numeric, Table, cast, delete, func, literal, select, union_all
from sqlalchemy.dialects.postgresql import insert

from app.database import database_connection
from app.models.movie import movies
from app.repositories.session_repository import active_session
from app.repositories.user_repository import lock_account

metadata = MetaData()


def _relation(kind):
    timestamp = "last_viewed_at" if kind == "history" else "updated_at" if kind == "ratings" else "created_at"
    fields = [Column(timestamp, DateTime(timezone=True))]
    if kind == "ratings":
        fields.extend([Column("rating", Numeric), Column("created_at", DateTime(timezone=True))])
    return Table(f"user_{kind}", metadata, Column("user_id", BigInteger, primary_key=True),
                 Column("movie_id", Integer, primary_key=True), *fields, schema="public")


kinds = {key: _relation(key) for key in ("favorites", "watchlist", "history", "ratings")}
imports = Table("user_library_imports", metadata, Column("user_id", BigInteger, primary_key=True), schema="public")


class SessionEnded(Exception):
    pass


def _authorize_write(connection, user_id, token):
    # Khóa hẹp theo thành viên: giữ đúng giới hạn lịch sử cả khi nhiều thiết bị mở phim.
    if lock_account(connection, user_id) is None or not active_session(connection, user_id, token):
        raise SessionEnded


def states(user_id, ids):
    if not ids:
        return {}
    pieces = []
    for kind in ("favorites", "watchlist", "ratings"):
        table = kinds[kind]
        score = table.c.rating if kind == "ratings" else cast(literal(None), Numeric)
        pieces.append(select(literal(kind), table.c.movie_id, score)
                      .where(table.c.user_id == user_id, table.c.movie_id.in_(ids)))
    result = {}
    with database_connection() as connection:
        for kind, id_, score in connection.execute(union_all(*pieces)):
            result.setdefault(id_, {})[kind] = float(score) if score is not None else True
    return result


def statistics(user_id):
    counts = [select(func.count()).where(table.c.user_id == user_id).scalar_subquery().label(kind)
              for kind, table in kinds.items()]
    used = select(imports.c.user_id).where(imports.c.user_id == user_id).exists().label("imported")
    with database_connection() as connection:
        return dict(connection.execute(select(*counts, used)).mappings().one())


def listing(user_id, kind, query, page, size, order):
    table = kinds[kind]
    timestamp = table.c.last_viewed_at if kind == "history" else table.c.updated_at if kind == "ratings" else table.c.created_at
    fields = [timestamp.label("library_time")]
    if kind == "ratings":
        fields.append(table.c.rating.label("personal_rating"))
    joined = table.join(movies, table.c.movie_id == movies.c.movie_id)
    conditions = [table.c.user_id == user_id]
    if query:
        conditions.append(func.strpos(movies.c.search_title, query) > 0)
    ordering = [timestamp.desc(), table.c.movie_id.desc()]
    if kind == "ratings" and order in {"high", "low"}:
        ordering.insert(0, table.c.rating.desc() if order == "high" else table.c.rating.asc())
    with database_connection() as connection:
        total = connection.scalar(select(func.count()).select_from(joined).where(*conditions))
        pages = max(1, (total + size - 1) // size)
        page = min(page, pages)
        rows = connection.execute(select(movies, *fields).select_from(joined).where(*conditions)
                                  .order_by(*ordering).limit(size).offset((page-1)*size)).mappings().all()
    return rows, total, page, pages


def mutate(user_id, token, kind, movie_id, *, enabled, rating=None):
    table = kinds[kind]
    with database_connection() as connection, connection.begin():
        _authorize_write(connection, user_id, token)
        if movie_id is not None and connection.scalar(select(movies.c.movie_id).where(movies.c.movie_id == movie_id)) is None:
            return False
        if not enabled:
            query = delete(table).where(table.c.user_id == user_id)
            if movie_id is not None:
                query = query.where(table.c.movie_id == movie_id)
            connection.execute(query)
            return
        values = dict(user_id=user_id, movie_id=movie_id)
        if kind == "ratings":
            values["rating"] = rating
        query = insert(table).values(**values)
        keys = [table.c.user_id, table.c.movie_id]
        if kind == "ratings":
            query = query.on_conflict_do_update(index_elements=keys,
                                                set_={"rating": rating, "updated_at": func.clock_timestamp()})
        elif kind == "history":
            query = query.on_conflict_do_update(index_elements=keys, set_={"last_viewed_at": func.clock_timestamp()})
        else:
            query = query.on_conflict_do_nothing(index_elements=keys)
        connection.execute(query)
        if kind == "history":
            extra = (select(table.c.movie_id).where(table.c.user_id == user_id)
                     .order_by(table.c.last_viewed_at.desc(), table.c.movie_id.desc()).offset(100))
            connection.execute(delete(table).where(table.c.user_id == user_id, table.c.movie_id.in_(extra)))
        return True


def import_watchlist(user_id, token, ids):
    table = kinds["watchlist"]
    with database_connection() as connection, connection.begin():
        _authorize_write(connection, user_id, token)
        written = connection.scalar(insert(imports).values(user_id=user_id)
                                    .on_conflict_do_nothing().returning(imports.c.user_id))
        if written is None:
            return False
        query = insert(table).from_select(["user_id", "movie_id"],
                                         select(literal(user_id), movies.c.movie_id).where(movies.c.movie_id.in_(ids)))
        connection.execute(query.on_conflict_do_nothing())
        return True

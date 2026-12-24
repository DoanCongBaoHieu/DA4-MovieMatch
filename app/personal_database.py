"""Separate pool and transaction-local ownership for MovieMatch member data."""
from contextlib import contextmanager
from functools import cache
from threading import Lock

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import setting
from app.database import DataSourceError, database_connection, postgres_url

RUNTIME_ROLE = "moviematch_runtime"
TABLES = (
    "users", "user_sessions", "user_avatars", "user_favorites", "user_watchlist",
    "user_history", "user_ratings", "user_library_imports", "user_preferences",
    "user_preference_movies",
)
_lock = Lock()


def sso_enabled():
    return setting("SSO_ENABLED", "false").casefold() == "true"


@cache
def _engine():
    url = postgres_url(setting("SUPABASE_DATABASE_URL"))
    if url.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
        raise DataSourceError("SUPABASE_DATABASE_URL phải bật TLS.")
    return create_engine(
        url, pool_size=2, max_overflow=1, pool_pre_ping=True, pool_timeout=5,
        pool_recycle=300, hide_parameters=True,
        connect_args={"connect_timeout": 5, "prepare_threshold": None},
        execution_options={"schema_translate_map": {"public": "movie"}},
    )


def bind_user(connection, user_id):
    connection.execute(text("SELECT set_config('moviematch.user_id', :uid, true)"), {"uid": str(user_id)})


@contextmanager
def personal_connection(user_id=None, *, token_hash=None, write=False):
    if not sso_enabled():
        with database_connection() as connection:
            if write:
                with connection.begin():
                    yield connection
            else:
                yield connection
        return

    if not setting("SUPABASE_DATABASE_URL"):
        raise DataSourceError("Thiếu SUPABASE_DATABASE_URL.")
    try:
        with _lock:
            engine = _engine()
        with engine.begin() as connection:
            if connection.scalar(text("SELECT current_user")) != RUNTIME_ROLE:
                raise DataSourceError("Sai role PostgreSQL của MovieMatch.")
            if user_id is not None:
                bind_user(connection, user_id)
            if token_hash is not None:
                connection.execute(text("SELECT set_config('moviematch.session_hash', :hash, true)"),
                                   {"hash": token_hash})
            yield connection
    except (SQLAlchemyError, OSError):
        raise DataSourceError("Cơ sở dữ liệu cá nhân chưa sẵn sàng.") from None


def check_personal_schema():
    with personal_connection() as connection:
        for name in TABLES:
            if not connection.scalar(text("SELECT row_security_active(to_regclass(:table))"),
                                     {"table": f"movie.{name}"}):
                raise DataSourceError("Thiếu migration hoặc RLS cho cơ sở dữ liệu MovieMatch.")


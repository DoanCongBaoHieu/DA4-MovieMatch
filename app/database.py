"""Kết nối PostgreSQL và ranh giới lỗi không lộ thông tin xác thực."""
import logging
from contextlib import contextmanager
from functools import cache
from threading import Lock

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from app.config import data_source, setting

_log = logging.getLogger(__name__)
_engine_lock = Lock()


class DataSourceError(RuntimeError):
    """Lỗi an toàn để chuyển thành HTTP 503."""


def postgres_url(value):
    try:
        url = make_url(value)
        if url.drivername in {"postgres", "postgresql", "postgresql+psycopg"} and url.host and url.database:
            return url.set(drivername="postgresql+psycopg")
    except (SQLAlchemyError, TypeError, ValueError):
        pass
    raise DataSourceError("Cấu hình kết nối PostgreSQL không hợp lệ.") from None


def active_source():
    source = data_source()
    if source not in {"local", "postgres"}:
        raise DataSourceError("DATA_SOURCE không hợp lệ.")
    return source


@cache
def _engine():
    url = postgres_url(setting("DATABASE_URL"))
    return create_engine(
        url, pool_size=2, max_overflow=1, pool_pre_ping=True, pool_timeout=5,
        pool_recycle=300, echo=False, hide_parameters=True, connect_args={"connect_timeout": 5},
    )


def engine():
    with _engine_lock:
        return _engine()


@contextmanager
def database_connection():
    try:
        with engine().connect() as connection:
            yield connection
    except (SQLAlchemyError, OSError, ValueError) as error:
        _log.warning("Nguồn PostgreSQL tạm thời không truy cập được (%s).", type(error).__name__)
        raise DataSourceError("Nguồn dữ liệu PostgreSQL chưa sẵn sàng.") from None


def maintenance_url(direct_only=False):
    direct = setting("DIRECT_DATABASE_URL")
    url = postgres_url(direct if direct_only else direct or setting("DATABASE_URL"))
    if direct_only and "-pooler" in url.host.split(".")[0]:
        raise DataSourceError("Cần chuỗi kết nối trực tiếp, không dùng pooler, để nạp dữ liệu.")
    return url.set(drivername="postgresql").render_as_string(hide_password=False)

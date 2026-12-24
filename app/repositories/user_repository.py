"""Các thao tác tài khoản PostgreSQL."""
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.database import database_connection
from app.models.user import users
from app.personal_database import sso_enabled


def credentials(email):
    query = select(users.c.id, users.c.password_hash, users.c.is_active).where(users.c.email == email)
    with database_connection() as connection:
        return connection.execute(query).mappings().one_or_none()


def create_user(connection, email, display_name, password_hash):
    query = (insert(users).values(email=email, display_name=display_name, password_hash=password_hash,
                                 last_login_at=func.now())
             .on_conflict_do_nothing(index_elements=[users.c.email]).returning(users.c.id))
    return connection.scalar(query)


def mark_login(connection, id_, expected_hash):
    query = (update(users).where(users.c.id == id_, users.c.is_active, users.c.password_hash == expected_hash)
             .values(last_login_at=func.now()).returning(users.c.id))
    return connection.scalar(query)


def account_credentials(id_):
    with database_connection() as connection:
        return connection.scalar(select(users.c.password_hash).where(users.c.id == id_, users.c.is_active))


def lock_account(connection, id_):
    field = users.c.id if sso_enabled() else users.c.password_hash
    return connection.scalar(select(field).where(users.c.id == id_, users.c.is_active).with_for_update())


def set_display_name(connection, id_, name):
    connection.execute(update(users).where(users.c.id == id_).values(display_name=name, updated_at=func.now()))


def set_password(connection, id_, encoded):
    connection.execute(update(users).where(users.c.id == id_).values(password_hash=encoded, updated_at=func.now()))

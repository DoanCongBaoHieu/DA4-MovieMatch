"""Truy vấn phiên bằng hash, không nhận token thô."""
from sqlalchemy import func, insert, literal, select, update

from app.personal_database import bind_user, personal_connection, sso_enabled
from app.models.user import users
from app.models.user_session import sessions
from app.models.user_avatar import avatars


def valid_member(token_hash):
    query = (select(users.c.id, users.c.display_name, users.c.email, users.c.created_at,
                    avatars.c.version.label("avatar_version"))
             .select_from(sessions.join(users).outerjoin(avatars, avatars.c.user_id == users.c.id))
             .where(sessions.c.token_hash == token_hash, sessions.c.revoked_at.is_(None),
                    sessions.c.expires_at > func.now(), users.c.is_active))
    with personal_connection(token_hash=token_hash) as connection:
        if sso_enabled():
            user_id = connection.scalar(select(sessions.c.user_id).where(
                sessions.c.token_hash == token_hash, sessions.c.revoked_at.is_(None),
                sessions.c.expires_at > func.now(),
            ))
            if user_id is None:
                return None
            bind_user(connection, user_id)
            query = query.where(users.c.id == user_id)
        return connection.execute(query).mappings().one_or_none()


def active_session(connection, user_id, token_hash):
    return connection.scalar(select(sessions.c.id).where(
        sessions.c.user_id == user_id, sessions.c.token_hash == token_hash,
        sessions.c.revoked_at.is_(None), sessions.c.expires_at > func.now(),
    )) is not None


def revoke_all(connection, user_id):
    connection.execute(update(sessions).where(sessions.c.user_id == user_id, sessions.c.revoked_at.is_(None))
                       .values(revoked_at=func.now()))


def create_session(connection, user_id, token_hash, expires_at):
    connection.execute(insert(sessions).values(user_id=literal(user_id), token_hash=token_hash, expires_at=expires_at))


def revoke_session(connection, token_hash):
    if token_hash:
        connection.execute(update(sessions).where(sessions.c.token_hash == token_hash, sessions.c.revoked_at.is_(None))
                           .values(revoked_at=func.now()))

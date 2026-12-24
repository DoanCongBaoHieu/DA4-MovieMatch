"""Provision a MovieMatch profile and an opaque, revocable app session."""
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from sqlalchemy import func, literal
from sqlalchemy.dialects.postgresql import insert

from app.models.user import users
from app.personal_database import personal_connection
from app.repositories.session_repository import create_session, revoke_session
from app.security.auth_security import session_hash, session_lifetime


def open_session(identity, old_hash):
    user_id, email, display_name, token_exp = identity
    now = datetime.now(timezone.utc)
    expires_at = min(datetime.fromtimestamp(token_exp, timezone.utc), now + timedelta(seconds=session_lifetime(False)))
    if (expires_at - now).total_seconds() < 1:
        raise ValueError("OIDC token expired")
    token = token_urlsafe(32)
    with personal_connection(user_id, write=True) as connection:
        statement = insert(users).values(id=literal(user_id), email=email, display_name=display_name, last_login_at=now)
        connection.execute(statement.on_conflict_do_update(
            index_elements=[users.c.id], set_={"email": email, "last_login_at": func.now()},
        ))
        revoke_session(connection, old_hash)
        create_session(connection, user_id, session_hash(token), expires_at)
    return token, int((expires_at - now).total_seconds())


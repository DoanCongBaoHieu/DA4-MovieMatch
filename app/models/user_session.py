"""Ánh xạ phiên đăng nhập phía máy chủ."""
from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Table, Text

from app.models.user import auth_metadata

sessions = Table(
    "user_sessions", auth_metadata,
    Column("id", BigInteger, primary_key=True),
    Column("user_id", ForeignKey("public.users.id"), nullable=False),
    Column("token_hash", Text, nullable=False),
    Column("created_at", DateTime(timezone=True)),
    Column("expires_at", DateTime(timezone=True)),
    Column("revoked_at", DateTime(timezone=True)),
    schema="public",
)

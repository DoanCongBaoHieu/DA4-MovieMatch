"""Ánh xạ bảng tài khoản, không tạo schema ở runtime."""
from sqlalchemy import BigInteger, Boolean, Column, DateTime, MetaData, Table, Text

auth_metadata = MetaData()
users = Table(
    "users", auth_metadata,
    Column("id", BigInteger, primary_key=True),
    Column("email", Text, nullable=False),
    Column("display_name", Text, nullable=False),
    Column("password_hash", Text, nullable=False),
    Column("avatar_url", Text),
    Column("is_active", Boolean, nullable=False),
    Column("created_at", DateTime(timezone=True)),
    Column("updated_at", DateTime(timezone=True)),
    Column("last_login_at", DateTime(timezone=True)),
    schema="public",
)

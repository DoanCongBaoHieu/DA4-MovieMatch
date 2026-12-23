"""Ảnh WebP được truy cập riêng, không nạp cùng thông tin phiên."""
from sqlalchemy import Column, DateTime, ForeignKey, LargeBinary, Table, Uuid

from app.models.user import auth_metadata

avatars = Table("user_avatars", auth_metadata,
                Column("user_id", ForeignKey("public.users.id"), primary_key=True),
                Column("image_webp", LargeBinary, nullable=False),
                Column("version", Uuid, nullable=False),
                Column("updated_at", DateTime(timezone=True)), schema="public")

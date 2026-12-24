from uuid import uuid4

from sqlalchemy import delete, literal, func, select
from sqlalchemy.dialects.postgresql import insert

from app.personal_database import personal_connection
from app.models.user_avatar import avatars


def store_avatar(connection, user_id, image):
    version = uuid4()
    query = insert(avatars).values(user_id=literal(user_id), image_webp=image, version=version)
    connection.execute(query.on_conflict_do_update(index_elements=[avatars.c.user_id], set_={
        "image_webp": query.excluded.image_webp, "version": query.excluded.version, "updated_at": func.now(),
    }))
    return version


def remove_avatar(connection, user_id):
    connection.execute(delete(avatars).where(avatars.c.user_id == user_id))


def avatar_image(user_id, version):
    with personal_connection(user_id) as connection:
        return connection.scalar(select(avatars.c.image_webp).where(
            avatars.c.user_id == user_id, avatars.c.version == version))

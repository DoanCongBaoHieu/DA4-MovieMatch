"""Migration độc lập cho xác thực. Mặc định không kết nối hoặc ghi."""
import argparse
from pathlib import Path
import sys

import psycopg

from app.database import DataSourceError, maintenance_url

SCHEMA = Path(__file__).with_name("migrations") / "001_auth.sql"
AVATARS_SCHEMA = SCHEMA.with_name("002_user_avatars.sql")
LIBRARY_SCHEMA = SCHEMA.with_name("003_user_library.sql")
PREFERENCES_SCHEMA = SCHEMA.with_name("004_user_preferences.sql")


def migrate(connection, expected_database, *, avatars_only=False, library_only=False, preferences_only=False):
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), pg_is_in_recovery()")
        database, replica = cursor.fetchone()
        if database != expected_database or replica:
            raise DataSourceError("Database đích không khớp hoặc chỉ đọc.")
        cursor.execute("SET LOCAL lock_timeout TO '5s'")
        cursor.execute("SET LOCAL statement_timeout TO '30s'")
        schema = PREFERENCES_SCHEMA if preferences_only else LIBRARY_SCHEMA if library_only else AVATARS_SCHEMA if avatars_only else SCHEMA
        cursor.execute(schema.read_text(encoding="utf-8"), prepare=False)
        if library_only or preferences_only:
            return
        if avatars_only:
            cursor.execute("SELECT user_id, image_webp, version, updated_at FROM public.user_avatars LIMIT 0")
            return
        cursor.execute("SELECT id, email, display_name, password_hash, is_active, avatar_url, created_at, updated_at, last_login_at FROM public.users LIMIT 0")
        cursor.execute("SELECT id, user_id, token_hash, expires_at, created_at, revoked_at FROM public.user_sessions LIMIT 0")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    migrations = parser.add_mutually_exclusive_group()
    migrations.add_argument("--avatars", action="store_true", help="Chỉ thực hiện migration 002_user_avatars.")
    migrations.add_argument("--library", action="store_true", help="Chỉ thực hiện migration 003_user_library.")
    migrations.add_argument("--preferences", action="store_true", help="Chỉ thực hiện migration 004_user_preferences.")
    parser.add_argument("--database-name")
    args = parser.parse_args(argv)
    if not args.apply:
        print("DRY-RUN:", "user_preferences" if args.preferences else "user_library" if args.library else "user_avatars" if args.avatars else "users, user_sessions", "— không kết nối.")
        return 0
    if not args.database_name:
        parser.error("Cần --database-name với --apply.")
    try:
        with psycopg.connect(maintenance_url(direct_only=True), connect_timeout=8) as connection:
            migrate(connection, args.database_name, avatars_only=args.avatars, library_only=args.library,
                    preferences_only=args.preferences)
        print("Migration hoàn tất:", "user_preferences" if args.preferences else "user_library" if args.library else "user_avatars" if args.avatars else "users, user_sessions")
        return 0
    except (DataSourceError, psycopg.Error, OSError, ValueError) as error:
        print("Migration chưa hoàn tất:", type(error).__name__)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

"""Mặc định dry-run; chỉ --apply mới nạp dữ liệu thông qua kết nối trực tiếp."""
import argparse
import csv
import sys
from pathlib import Path

import psycopg

from app.catalog import normalize_title
from app.database import DataSourceError, maintenance_url
from scripts.postgres_data import (
    DatasetError, MOVIE_COLUMNS, PAIR_COLUMNS, compare_dataset, read_database, read_dataset, validate_dataset,
)

SCHEMA = Path(__file__).with_name("schema.sql")
SPECS = (("movies", MOVIE_COLUMNS + ", search_title", "movie_id"),
         ("movie_similarities", PAIR_COLUMNS, "movie_id, similar_movie_id"))


def load_transaction(connection, database_name, dataset=None):
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL search_path TO public")
        cursor.execute("SET LOCAL lock_timeout TO '10s'")
        cursor.execute("SET LOCAL statement_timeout TO '120s'")
        cursor.execute("SELECT current_database()")
        if cursor.fetchone()[0] != database_name:
            raise DatasetError("Tên database thực tế không khớp --database-name.")
        cursor.execute(SCHEMA.read_text(encoding="utf-8"), prepare=False)
        if dataset is None:
            return None
        cursor.execute("LOCK TABLE public.movies, public.movie_similarities IN SHARE ROW EXCLUSIVE MODE")
        for (table, columns, key), records in zip(SPECS, dataset):
            staging = "stage_" + table
            cursor.execute(f"CREATE TEMP TABLE {staging} (LIKE public.{table}) ON COMMIT DROP")
            with cursor.copy(f"COPY pg_temp.{staging} ({columns}) FROM STDIN") as copy:
                for record in records:
                    copy.write_row((*record, normalize_title(record[1])) if table == "movies" else record)
            keys = set(key.split(", "))
            updates = ", ".join(f"{column} = EXCLUDED.{column}" for column in columns.split(", ") if column not in keys)
            cursor.execute(
                f"INSERT INTO public.{table} ({columns}) SELECT {columns} FROM pg_temp.{staging} "
                f"ON CONFLICT ({key}) DO UPDATE SET {updates}"
            )
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        return compare_dataset(*dataset, *read_database(cursor))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true", help="Kiểm tra CSV, không đọc chuỗi kết nối hoặc mở database.")
    modes.add_argument("--schema-only", action="store_true", help="Tạo hai bảng và chỉ mục, không nhập CSV.")
    modes.add_argument("--apply", action="store_true", help="Tạo schema và nạp dữ liệu trong một transaction.")
    parser.add_argument("--database-name", help="Tên database đích, bắt buộc nếu chạy ghi.")
    args = parser.parse_args(argv)
    if (args.schema_only or args.apply) and not args.database_name:
        parser.error("--database-name là bắt buộc với --schema-only hoặc --apply.")
    try:
        dataset = None if args.schema_only else read_dataset()
        stats = validate_dataset(*dataset) if dataset else None
        if not (args.schema_only or args.apply):
            print("DRY-RUN: Không kết nối PostgreSQL.", stats)
            return 0
        with psycopg.connect(maintenance_url(direct_only=True), connect_timeout=8) as connection:
            loaded = load_transaction(connection, args.database_name, dataset)
        print("Đã nạp và đối chiếu PostgreSQL:" if args.apply else "Đã tạo schema.", loaded or "")
    except (DataSourceError, DatasetError) as error:
        print("Không hoàn tất:", error)
        return 1
    except (psycopg.Error, OSError, ValueError, KeyError, csv.Error) as error:
        print(f"Không hoàn tất ({type(error).__name__}). Kiểm tra cấu hình, quyền và tệp đầu vào. "
              "Transaction đang chạy sẽ được rollback.")
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())

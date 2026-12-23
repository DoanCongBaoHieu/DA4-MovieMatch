"""Đối chiếu PostgreSQL với từng hàng của bộ dữ liệu DA4, chỉ đọc."""
import argparse
import csv
import json
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import psycopg

from app.database import DataSourceError, maintenance_url
from scripts.postgres_data import DatasetError, compare_dataset, read_database, read_dataset, validate_dataset


def verify_runtime(base_url):
    url = urlsplit(base_url)
    if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"} or url.username or url.password:
        raise DatasetError("--web-url chỉ nhận địa chỉ HTTP localhost không có thông tin xác thực.")

    def load(path, data=None):
        body = json.dumps(data).encode("utf-8") if data is not None else None
        request = Request(base_url.rstrip("/") + path, data=body, headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    if load("/ready").get("source") != "postgres":
        raise DatasetError("Website chưa chạy bằng nguồn postgres.")
    for ids, source, first in (([1], "collaborative", 3114), ([109487, 79132], "collaborative", 64614),
                               ([164909], "genre_fallback", None)):
        result = load("/api/recommendations/personal", {"movie_ids": ids})
        if result["source"] != source or not result["items"] or (first and result["items"][0]["movieId"] != first):
            raise DatasetError("Kết quả cá nhân không khớp ca kiểm tra bước 6.")
    for members, expected in (
        ([[1], [6377]], ["The Incredibles", "Toy Story 3", "Monsters, Inc.", "Mary Poppins"]),
        ([[109487], [79132]], ["Gran Torino", "The Prestige"]),
        ([[1], [109487]], []),
    ):
        result = load("/api/recommendations/group", {"members": members})
        if [movie["title"] for movie in result["items"]] != expected or (not expected and len(result["nominees"]) != 4):
            raise DatasetError("Kết quả nhóm không khớp ca kiểm tra bước 6.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Chỉ xác minh CSV, không kết nối PostgreSQL.")
    parser.add_argument("--web-url", help="Đối chiếu thêm API cá nhân và nhóm trên localhost ở chế độ postgres.")
    args = parser.parse_args(argv)
    try:
        dataset = read_dataset()
        stats = validate_dataset(*dataset)
        if args.dry_run:
            print("DRY-RUN: Không kết nối PostgreSQL.", stats)
            return 0
        with psycopg.connect(maintenance_url(), connect_timeout=8) as connection, connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            cursor.execute("SET LOCAL statement_timeout TO '30s'")
            stats = compare_dataset(*dataset, *read_database(cursor))
        if args.web_url:
            verify_runtime(args.web_url)
            print("Gợi ý cá nhân và nhóm khớp bộ kết quả đối chiếu.")
        print("Đã đối chiếu toàn bộ phim, liên kết và điểm/thứ hạng; không ghi PostgreSQL.", stats)
    except (DataSourceError, DatasetError) as error:
        print("Không xác minh được:", error)
        return 1
    except (psycopg.Error, OSError, ValueError, KeyError, csv.Error) as error:
        print(f"Không xác minh được ({type(error).__name__}). Kiểm tra kết nối, schema và tệp đầu vào.")
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())

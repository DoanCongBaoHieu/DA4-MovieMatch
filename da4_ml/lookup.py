"""Chỉ dùng thư viện chuẩn. Khởi tạo một lần khi web cần đọc danh sách gợi ý."""
from collections import defaultdict
from csv import DictReader
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

TABLE = Path(__file__).resolve().parent / "output" / "similarities_ready.csv"


class Neighbor(NamedTuple):
    similar_movie_id: int
    similarity: float
    common_raters: int
    rank: int


@lru_cache(maxsize=1)
def _index():
    groups = defaultdict(list)
    with TABLE.open(encoding="utf-8-sig", newline="") as csvfile:
        for row in DictReader(csvfile):
            groups[int(row["movie_id"])].append(Neighbor(
                int(row["similar_movie_id"]), float(row["similarity"]),
                int(row["common_raters"]), int(row["rank"])))
    return {key: tuple(sorted(items, key=lambda x: x.rank)) for key, items in groups.items()}


def get_similar(movie_id: int, limit: int = 20) -> list[dict]:
    """Trả về danh sách rỗng nếu phim không có láng giềng. Router kiểm tra ID hợp lệ."""
    if not 1 <= limit <= 20:
        raise ValueError("limit must be between 1 and 20")
    return [neighbor._asdict() for neighbor in _index().get(movie_id, ())[:limit]]

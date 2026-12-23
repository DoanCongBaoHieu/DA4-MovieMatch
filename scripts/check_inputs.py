"""Kiểm tra bộ dữ liệu gốc, không cần cài thư viện bên ngoài."""
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "ml-latest-small"
EXPECTED = {"movies": 9742, "ratings": 100836, "tags": 3683, "links": 9742}


def check():
    ids = set()
    users = set()
    for name, expected in EXPECTED.items():
        path = DATA / (name + ".csv")
        total = 0
        with path.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                total += 1
                movie_id = int(row["movieId"])
                if name == "movies":
                    if movie_id in ids:
                        raise ValueError(f"Duplicate movieId {movie_id}")
                    ids.add(movie_id)
                elif movie_id not in ids:
                    raise ValueError(f"Missing movie {movie_id} in movies.csv")
                if name == "ratings":
                    users.add(int(row["userId"]))
                    if float(row["rating"]) not in {n / 2 for n in range(1, 11)}:
                        raise ValueError(f"Invalid rating on row {total + 1}")
        if total != expected:
            raise ValueError(f"{path.name} expected {expected} rows, found {total}")
        print(f"OK  {path.name}  {total}")
    if len(users) != 610:
        raise ValueError(f"Expected 610 raters, found {len(users)}")
    print("OK  610 users")
    for kind, size in (("films", 36), ("banners", 4)):
        paths = list((ROOT / "app" / "static" / "images" / kind).glob("*.webp"))
        if len(paths) != size or any(int(p.stem) not in ids for p in paths):
            raise ValueError(f"Check image files in {kind}")
        print(f"OK  {len(paths)} {kind}")


if __name__ == "__main__":
    try:
        check()
    except (ValueError, OSError, csv.Error, KeyError) as exc:
        sys.exit(f"ERROR {exc}")

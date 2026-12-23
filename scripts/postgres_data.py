"""Đọc và kiểm tra bộ dữ liệu nhập PostgreSQL, không cần kết nối."""
from collections import defaultdict
from csv import DictReader
from struct import pack, unpack

from app.catalog import DATA, ROOT, display_title, normalize_title

OUTPUT = ROOT.parent / "da4_ml" / "output"
EXPECTED = {"movies": 9742, "similarities": 45324, "with_neighbors": 2269,
            "unrated": 18, "missing_tmdb": 8}
MOVIE_COLUMNS = "movie_id, title, genres, release_year, average_rating, rating_count, tmdb_id, imdb_id"
PAIR_COLUMNS = "movie_id, similar_movie_id, similarity, common_raters, rank"


class DatasetError(ValueError):
    """Lỗi dữ liệu có thông báo an toàn."""


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from DictReader(stream)


def read_dataset(output=OUTPUT, links_file=DATA / "links.csv"):
    links = {}
    for row in rows(links_file):
        id_ = int(row["movieId"])
        if id_ in links:
            raise DatasetError("links.csv có movieId trùng.")
        tmdb = int(row["tmdbId"]) if row["tmdbId"] else None
        imdb = row["imdbId"] or None
        links[id_] = tmdb, imdb
    movies = []
    for row in rows(output / "movies_ready.csv"):
        id_ = int(row["movie_id"])
        title, year = display_title(row["title"])
        count = int(row["rating_count"])
        rating = float(row["average_rating"])
        if count == 0 and rating != 0:
            raise DatasetError("Điểm xuất dữ liệu của phim chưa đánh giá không bằng 0.")
        if id_ not in links:
            raise DatasetError("Thiếu liên kết MovieLens cho phim trong bảng kết quả.")
        movies.append((id_, title, row["genres"], int(year) if year else None,
                       rating if count else None, count, *links[id_]))
    if set(links) != {movie[0] for movie in movies}:
        raise DatasetError("Tập movieId giữa links.csv và movies_ready.csv không khớp.")
    similarities = [
        (int(row["movie_id"]), int(row["similar_movie_id"]), float(row["similarity"]),
         int(row["common_raters"]), int(row["rank"]))
        for row in rows(output / "similarities_ready.csv")
    ]
    return movies, similarities


def validate_dataset(movies, similarities, *, expected=None):
    counts = {}
    for id_, title, genres, year, rating, count, tmdb, imdb in movies:
        if not 0 < id_ <= 2147483647 or id_ in counts or not title.strip() or not genres.strip():
            raise DatasetError("Có phim thiếu tên, thiếu thể loại hoặc trùng/sai movieId.")
        if count < 0 or (count == 0 and rating is not None) or (count > 0 and not (rating is not None and 0.5 <= rating <= 5)):
            raise DatasetError("Có điểm trung bình hoặc số lượt đánh giá không hợp lệ.")
        if tmdb is not None and not 0 < tmdb <= 2147483647:
            raise DatasetError("Có tmdb_id không hợp lệ.")
        if imdb is not None and not (imdb.isascii() and imdb.isdecimal()):
            raise DatasetError("Có imdb_id không hợp lệ.")
        counts[id_] = count

    paired = set()
    ranks = defaultdict(dict)
    for source, target, score, raters, rank in similarities:
        if source not in counts or target not in counts:
            raise DatasetError("Có quan hệ gợi ý tham chiếu phim không tồn tại.")
        if source == target or (source, target) in paired:
            raise DatasetError("Có quan hệ tự gợi ý hoặc cặp phim trùng.")
        if not 0 < score <= 1 or min(counts[source], counts[target]) < 10 or not 3 <= raters <= min(counts[source], counts[target]):
            raise DatasetError("Có điểm tương đồng hoặc số người cùng chấm không hợp lệ.")
        if not 1 <= rank <= 20 or rank in ranks[source]:
            raise DatasetError("Có thứ hạng trùng hoặc ngoài khoảng 1–20.")
        paired.add((source, target))
        ranks[source][rank] = score, target, raters
    for entries in ranks.values():
        if set(entries) != set(range(1, len(entries) + 1)):
            raise DatasetError("Thứ hạng không liên tục.")
        scores = [entries[i][0] for i in range(1, len(entries) + 1)]
        if scores != sorted(scores, reverse=True):
            raise DatasetError("Điểm tương đồng không giảm theo thứ hạng.")

    stats = {"movies": len(movies), "similarities": len(similarities), "with_neighbors": len(ranks),
             "unrated": sum(count == 0 for count in counts.values()),
             "missing_tmdb": sum(row[-2] is None for row in movies)}
    if expected is None:
        expected = EXPECTED
    if stats != expected:
        raise DatasetError("Số lượng phim hoặc quan hệ khác bộ kết quả MovieLens đã kiểm tra.")
    if expected == EXPECTED:
        if sum(counts.values()) != 100836:
            raise DatasetError("Tổng lượt đánh giá không khớp MovieLens.")
        toy_story = ranks.get(1, {}).get(1)
        interstellar = ranks.get(109487, {}).get(1)
        if (not toy_story or abs(toy_story[0] - 0.372693) > 0.00000004 or toy_story[1:] != (3114, 81)
                or not interstellar or interstellar[1] != 97938 or 164909 in ranks):
            raise DatasetError("Các kết quả mẫu không khớp bảng mô hình DA4.")
    return stats


def real(value):
    return unpack("f", pack("f", value))[0] if value is not None else None


def compare_dataset(expected_movies, expected_pairs, movies, pairs):
    stats = validate_dataset(movies, pairs)
    expected_movie_rows = {row[0]: (*row[:4], real(row[4]), *row[5:]) for row in expected_movies}
    expected_pair_rows = {row[:2]: (*row[:2], real(row[2]), *row[3:]) for row in expected_pairs}
    stored_movies = {row[0]: (*row[:4], real(row[4]), *row[5:]) for row in movies}
    stored_pairs = {row[:2]: (*row[:2], real(row[2]), *row[3:]) for row in pairs}
    if expected_movie_rows != stored_movies or expected_pair_rows != stored_pairs:
        raise DatasetError("Dữ liệu PostgreSQL không khớp dữ liệu nhập (so sánh theo độ chính xác REAL).")
    return stats


def read_database(cursor):
    cursor.execute("SELECT " + MOVIE_COLUMNS + ", search_title FROM public.movies")
    movies = []
    for row in cursor.fetchall():
        if row[-1] != normalize_title(row[1]):
            raise DatasetError("Khóa tìm kiếm trong PostgreSQL không khớp tên phim.")
        movies.append(row[:-1])
    cursor.execute("SELECT " + PAIR_COLUMNS + " FROM public.movie_similarities")
    return movies, cursor.fetchall()

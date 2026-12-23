"""Danh mục minh họa. Điểm và lượt đánh giá được tính trực tiếp từ MovieLens."""
import csv
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def normalize_title(text):
    text = unicodedata.normalize("NFD", text.casefold()).replace("đ", "d")
    return " ".join("".join(char for char in text if not unicodedata.combining(char)).split())
DATA = ROOT.parent / "data" / "ml-latest-small"
ART = ROOT / "static" / "images"

LANDSCAPE = {164179, 134130, 176371, 104841, 7361, 106920, 1682, 48780, 109374, 112552, 1721, 3578}

GENRES = {
    "Action": "Hành động", "Adventure": "Phiêu lưu", "Animation": "Hoạt hình",
    "Children": "Thiếu nhi", "Comedy": "Hài", "Crime": "Tội phạm",
    "Drama": "Chính kịch", "Fantasy": "Kỳ ảo", "Mystery": "Bí ẩn",
    "Musical": "Nhạc kịch", "Romance": "Tình cảm", "Sci-Fi": "Khoa học viễn tưởng",
    "Thriller": "Giật gân", "War": "Chiến tranh", "Documentary": "Tài liệu",
    "Film-Noir": "Phim noir", "Horror": "Kinh dị", "Western": "Viễn Tây", "IMAX": "IMAX",
}
PICKS = {
    "solo": [79132, 164909, 58559, 5618, 2959, 2571],
    "date": [164909, 106920, 1721, 7361, 31658, 356],
    "friends": [122882, 79132, 2571, 58559, 109374, 3578],
    "family": [1, 6377, 68954, 50872, 177765, 134853],
}
SPOTLIGHT = {
    109487: ("Sci-Fi", "Khi Trái Đất dần cạn sự sống, Cooper rời xa con gái để đi tìm một mái nhà mới cho nhân loại bên kia hố sâu vũ trụ."),
    79132: ("Sci-Fi", "Cobb có thể đánh cắp bí mật trong giấc mơ. Để được về nhà, anh phải làm điều ngược lại và gieo một ý tưởng vào tâm trí người khác."),
    164909: ("Romance", "Giữa Los Angeles, một nghệ sĩ piano và một diễn viên trẻ tìm thấy nhau khi cả hai còn đang đi tìm chỗ đứng cho giấc mơ của mình."),
    5618: ("Animation", "Để cứu cha mẹ, Chihiro phải tự tìm đường giữa thế giới linh hồn và ghi nhớ điều quan trọng nhất của mình, đó là tên thật."),
}


def rows(filename):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as file:
        yield from csv.DictReader(file)


def display_title(title):
    # MovieLens có các tên như "Matrix, The (1999)".
    year = re.search(r"\((\d{4})\)\s*$", title)
    name = " ".join((title[:year.start()] if year else title).split())
    article = re.match(r"^(.*), (The|A|An)(?= \(|$)(.*)$", name)
    if article:
        name = f"{article[2]} {article[1]}{article[3]}"
    if name.startswith("Spirited Away ("):
        name = "Spirited Away"
    return name, year.group(1) if year else ""

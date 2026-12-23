"""Chuẩn bị dữ liệu thư viện cho thẻ phim dùng chung."""
from zoneinfo import ZoneInfo

from app.catalog import normalize_title
from app.repositories import library_repository
from app.services.movie_service import movie_view

SECTIONS = {
    "favorites": ("Yêu thích", "heart"),
    "watchlist": ("Tủ phim", "bookmark"),
    "history": ("Lịch sử", "clock"),
    "ratings": ("Đánh giá của tôi", "star"),
}


def page_for(user_id, kind, query, page, size, order):
    rows, total, current, pages = library_repository.listing(user_id, kind, normalize_title(query), page, size, order)
    items = []
    for row in rows:
        entry = {**movie_view(row), "library_time": row["library_time"].astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat()}
        if kind == "ratings":
            entry["personal_rating"] = float(row["personal_rating"])
        items.append(entry)
    return {"items": items, "total": total, "page": current, "pages": pages}

"""API riêng tư cho thư viện phim; không đọc user_id từ client."""
import json
from math import isfinite
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from app.auth_dependencies import auth_context, require_member
from app.repositories import library_repository as repo
from app.routers.auth import check_csrf
from app.services.library_service import page_for
from app.repositories.preference_repository import save_preferences
from app.services.member_preference_service import personalized

router = APIRouter(prefix="/api/library")
Kind = Literal["favorites", "watchlist", "history", "ratings"]


def checked_ids(value):
    if not isinstance(value, list) or len(value) > 500 or any(type(i) is not int or not 0 < i < 2**31 for i in value):
        raise HTTPException(422, "Danh sách mã phim không hợp lệ.")
    return list(dict.fromkeys(value))


def valid_rating(value):
    if type(value) not in (int, float) or not .5 <= value <= 5 or not isfinite(value) or value * 2 % 1:
        raise HTTPException(422, "Chọn điểm từ 0,5 đến 5, theo bước nửa sao.")
    return value


async def read_payload(request):
    check_csrf(request, {"csrf": request.headers.get("x-csrf")})
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "Định dạng không được hỗ trợ.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            raise HTTPException(413, "Dữ liệu quá dài.")
        body.extend(chunk)
    try:
        value = json.loads(body)
        if isinstance(value, dict):
            return value
    except (ValueError, UnicodeError):
        pass
    raise HTTPException(400, "Dữ liệu không hợp lệ.")


@router.get("/states")
def states(ids: str = Query(max_length=6000), member=Depends(require_member)):
    try:
        values = [int(s) for s in ids.split(",")] if ids else []
    except ValueError:
        raise HTTPException(422, "Danh sách mã phim không hợp lệ.") from None
    return repo.states(member["id"], checked_ids(values))


@router.get("/preferences")
def member_preferences(member=Depends(require_member)):
    return personalized(member["id"])


@router.post("/preferences")
async def update_preferences(request: Request, member=Depends(require_member)):
    data = await read_payload(request)
    mode = data.get("mode")
    if not isinstance(mode, str) or mode not in {"auto", "manual"}:
        raise HTTPException(422, "Chọn chế độ gợi ý hợp lệ.")
    ids = checked_ids(data.get("ids", []))
    if mode == "manual" and (not 1 <= len(ids) <= 5 or len(ids) != len(data["ids"])):
        raise HTTPException(422, "Chọn từ 1 đến 5 phim khác nhau.")
    if not await write(request, member, save_preferences, mode, ids):
        raise HTTPException(422, "Có phim không tồn tại.")
    return {"saved": True}


@router.get("/stats")
def statistics(member=Depends(require_member)):
    return repo.statistics(member["id"])


@router.get("/list/{kind}")
def listing(kind: Kind, q: str = Query("", max_length=160), page: int = Query(1, ge=1, le=10000),
            size: int = Query(24, ge=1, le=24), sort: Literal["recent", "high", "low"] = "recent",
            member=Depends(require_member)):
    return page_for(member["id"], kind, q, page, size, sort)


async def write(request, member, operation, *args, **kwargs):
    try:
        return await run_in_threadpool(operation, member["id"], auth_context(request).token_hash, *args, **kwargs)
    except repo.SessionEnded:
        raise HTTPException(401, "Phiên đã hết hạn. Hãy đăng nhập lại.") from None


@router.post("/item/{kind}/{movie_id}")
async def set_item(request: Request, kind: Kind, movie_id: int, member=Depends(require_member)):
    data = await read_payload(request)
    checked_ids([movie_id])
    enabled = data.get("enabled")
    if type(enabled) is not bool:
        raise HTTPException(422, "Trạng thái không hợp lệ.")
    rating = valid_rating(data.get("rating")) if enabled and kind == "ratings" else None
    result = await write(request, member, repo.mutate, kind, movie_id, enabled=enabled, rating=rating)
    if result is False:
        raise HTTPException(404, "Không tìm thấy phim.")
    return {"enabled": enabled, "rating": rating}


@router.post("/history/clear")
async def clear_history(request: Request, member=Depends(require_member)):
    data = await read_payload(request)
    if data.get("confirm") is not True:
        raise HTTPException(422, "Cần xác nhận xóa lịch sử.")
    await write(request, member, repo.mutate, "history", None, enabled=False)
    return {"cleared": True}


@router.post("/import-watchlist")
async def import_watchlist(request: Request, member=Depends(require_member)):
    data = await read_payload(request)
    ids = checked_ids(data.get("ids"))
    if data.get("scope") != member["scope"] or data.get("confirm") is not True or not ids:
        raise HTTPException(422, "Cần xác nhận nhập tủ phim của tài khoản này.")
    if not await write(request, member, repo.import_watchlist, ids):
        raise HTTPException(409, "Tủ phim cũ đã được nhập.")
    return {"imported": True}

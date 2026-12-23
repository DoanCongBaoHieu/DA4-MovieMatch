"""Điểm truy cập trang chủ và trạng thái cục bộ."""
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse

from app.services.home import render_home
from app.services.context_picks import RECENT_LIMIT, pick_movie
from app.services.movie_service import check_ready, poster_ids

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def home():
    return render_home()


@router.get("/api/discovery/pick")
def discovery_pick(context: Literal["solo", "date", "friends", "family"],
                   recent: Annotated[list[int] | None, Query(max_length=RECENT_LIMIT)] = None):
    movie = pick_movie(context, recent or [])
    if movie is None:
        raise HTTPException(404, "Chưa có phim phù hợp.")
    return movie


@router.get("/health")
def health():
    return {"status": "ok", "movies": len(poster_ids())}


@router.get("/ready")
def ready():
    return {"status": "ready", "source": check_ready()}

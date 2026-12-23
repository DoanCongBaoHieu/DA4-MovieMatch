"""Trang chọn gu và API tổng hợp gợi ý."""
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, StrictInt

from app.services.group_recommendation_service import group_recommendations
from app.services.home import templates
from app.services.movie_service import movies_by_ids
from app.services.preference_service import personal_recommendations

router = APIRouter()
MovieIds = Annotated[list[StrictInt], Field(min_length=1, max_length=5)]


class PersonalRequest(BaseModel):
    movie_ids: MovieIds


class GroupRequest(BaseModel):
    members: Annotated[list[MovieIds], Field(min_length=2, max_length=5)]


def validated_movies(members):
    if any(len(set(ids)) != len(ids) for ids in members):
        raise HTTPException(status_code=422, detail="Không chọn trùng phim cho cùng một người.")
    ids = {id_ for movie_ids in members for id_ in movie_ids}
    catalog = movies_by_ids(ids)
    if len(catalog) != len(ids):
        raise HTTPException(status_code=422, detail="Có phim không tồn tại trong danh mục.")
    return catalog


@router.get("/preferences", response_class=HTMLResponse)
def preferences_page():
    return templates.get_template("pages/preferences.html").render(
        static="/static", online=True, page="preferences", page_title="Gợi ý theo gu", catalog={"movies": []},
    )


@router.post("/api/recommendations/personal")
def personal_api(body: PersonalRequest):
    return personal_recommendations(body.movie_ids, validated_movies([body.movie_ids]))


@router.post("/api/recommendations/group")
def group_api(body: GroupRequest):
    return group_recommendations(body.members, validated_movies(body.members))

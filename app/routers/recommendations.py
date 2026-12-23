"""Điểm vào web và API cho bảng gợi ý MovieLens."""
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

from app.routers.movies import movie_details, movie_not_found
from app.services.home import templates
from app.services.movie_service import movie_by_id
from app.services.recommendation_service import MAX_RECOMMENDATIONS, recommend, recommendation_label
from app.services.search_service import number

router = APIRouter()


@router.get("/api/movies/{movie_id}/similar")
def similar_movies(movie_id: int, limit: Annotated[int, Query(ge=1, le=MAX_RECOMMENDATIONS)] = MAX_RECOMMENDATIONS):
    return recommend(movie_details(movie_id), limit)


@router.get("/recommendations/{movie_id}", response_class=HTMLResponse)
def recommendations_page(movie_id: str):
    movie = movie_by_id(number(movie_id))
    if movie is None:
        return movie_not_found()
    result = recommend(movie)
    label = recommendation_label(result["source"])
    return templates.get_template("pages/recommendations.html").render(
        static="/static", online=True, page="recommendations", page_title=f"{label} · {movie['title']}",
        catalog={"movies": result["items"]}, movie=movie, result=result, label=label,
    )

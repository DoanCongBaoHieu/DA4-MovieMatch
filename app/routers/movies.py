"""Trang Khám phá và API danh mục."""
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from app.services.home import templates
from app.catalog import SPOTLIGHT
from app.services.movie_service import filter_options, movie_by_id, movies_by_ids, tmdb_link_for
from app.services.recommendation_service import recommend, recommendation_label
from app.services.search_service import MAX_PAGE_SIZE, RATINGS, SORTS, VOTES, default_sort, number, quick_movies, search_filters, search_movies
from app.services.tmdb_service import tmdb_service

router = APIRouter()


def request_filters(request):
    params = dict(request.query_params)
    params["genre"] = request.query_params.getlist("genre")
    return params


def explore_url(filters, page=1):
    params = {key: value for key, value in filters.items() if value not in (None, "", [])}
    if params.get("sort") == default_sort(params.get("q")) or (not params.get("q") and params.get("sort") == "relevance"):
        params.pop("sort", None)
    if page > 1:
        params["page"] = page
    return "/explore" + ("?" + urlencode(params, doseq=True) if params else "")


def filter_chips(filters, genres):
    chips = []
    if filters["q"]:
        remaining = {**filters, "q": None}
        if filters["sort"] == default_sort(filters["q"]):
            remaining["sort"] = None
        chips.append((f"Từ khóa: {filters['q']}", explore_url(remaining)))
    start, end = filters["year_from"], filters["year_to"]
    if start and end and start == end:
        chips.append((f"Năm {start}", explore_url({**filters, "year_from": None, "year_to": None})))
    else:
        for key, label in (("year_from", "Từ năm"), ("year_to", "Đến năm")):
            if filters[key]:
                chips.append((f"{label} {filters[key]}", explore_url({**filters, key: None})))
    for genre in filters["genre"]:
        remaining = [key for key in filters["genre"] if key != genre]
        chips.append((genres[genre], explore_url({**filters, "genre": remaining})))
    if filters["min_rating"]:
        rating = f"{filters['min_rating']:.1f}".replace(".", ",")
        chips.append((f"Từ {rating}/5", explore_url({**filters, "min_rating": None})))
    if filters["min_votes"]:
        chips.append((f"Từ {filters['min_votes']} lượt", explore_url({**filters, "min_votes": None})))
    if filters["sort"] != default_sort(filters["q"]):
        chips.append((f"Sắp xếp: {SORTS[filters['sort']]}", explore_url({**filters, "sort": None})))
    return chips


def page_links(current, last):
    pages = sorted({1, last, *range(max(1, current - 1), min(last, current + 1) + 1)})
    links = []
    for page in pages:
        if links and page - links[-1] > 1:
            links.append(None)
        links.append(page)
    return links


@router.get("/explore", response_class=HTMLResponse)
def explore(request: Request):
    params = request_filters(request)
    params.pop("page_size", None)
    try:
        filters = search_filters(params)
        result = search_movies(params, filters=filters)
        options = filter_options()
    except (OSError, ValueError):
        return HTMLResponse(templates.get_template("pages/explore.html").render(
            static="/static", online=True, explore=True, catalog={"movies": []}, failed=True,
        ), status_code=503)
    page, last = result["page"], result["total_pages"]
    recent_years = options["years"][:8]
    start, end = filters["year_from"], filters["year_to"]
    exact_year = start if start == end and start in recent_years else None
    year_mode = exact_year or ("range" if start or end else "")
    chips = filter_chips(filters, dict(options["genres"]))
    return templates.get_template("pages/explore.html").render(
        static="/static", online=True, explore=True, catalog={"movies": result["items"]},
        result=result, filters=filters, options=options, ratings=RATINGS, votes=VOTES,
        sorts=SORTS, chips=chips, active_filter_count=len(chips) - bool(filters["q"]),
        clear_url=explore_url({"q": filters["q"]}),
        filters_open=params.get("filters") == "open", default_sort=default_sort(filters["q"]),
        recent_years=recent_years, year_mode=year_mode,
        links=page_links(page, last) if last > 1 else [],
        page_url=lambda target: explore_url(filters, target),
    )


@router.get("/api/movies")
def list_movies(request: Request):
    ids = request.query_params.getlist("id")
    if not ids:
        return search_movies(request_filters(request))
    parsed = [number(raw) for raw in ids]
    if len(parsed) > MAX_PAGE_SIZE or any(id_ is None or id_ < 1 for id_ in parsed):
        raise HTTPException(status_code=422, detail="Danh sách mã phim không hợp lệ.")
    movies = movies_by_ids(parsed)
    items = [movies[id_] for id_ in dict.fromkeys(parsed) if id_ in movies]
    return {"items": items, "total": len(items), "page": 1, "page_size": len(parsed),
            "total_pages": int(bool(items))}


@router.get("/api/movies/search")
def quick_search(q: str = ""):
    return {"items": quick_movies(q)}


@router.get("/api/movies/{movie_id}")
def movie_details(movie_id: int):
    movie = movie_by_id(movie_id)
    if movie is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phim.")
    return movie


@router.get("/api/movies/{movie_id}/metadata")
def movie_metadata(movie_id: int, response: Response):
    link = tmdb_link_for(movie_id)
    if link is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phim.")
    result = tmdb_service().get(link[0])
    response.headers["Cache-Control"] = "public, max-age=120" if result["status"] == "ok" else "no-store"
    return result


def movie_not_found():
    return HTMLResponse(templates.get_template("pages/movie_not_found.html").render(
        static="/static", online=True, page="not-found", page_title="Không tìm thấy phim",
        catalog={"movies": []},
    ), status_code=404)


@router.get("/movies/{movie_id}", response_class=HTMLResponse)
def movie_page(movie_id: str):
    id_ = number(movie_id)
    movie = movie_by_id(id_)
    if movie is None:
        return movie_not_found()
    result = recommend(movie)
    related = result["items"][:6]
    label = recommendation_label(result["source"])
    backdrop = f"/static/images/banners/{id_}.webp" if id_ in SPOTLIGHT else None
    return templates.get_template("pages/movie_detail.html").render(
        static="/static", online=True, page="detail", page_title=movie["title"],
        catalog={"movies": [movie, *related]}, movie=movie, related=related, backdrop=backdrop,
        related_label=label, related_source=result["source"], more_recommendations=len(result["items"]) > len(related),
    )


@router.get("/credits", response_class=HTMLResponse)
def credits_page():
    return templates.get_template("pages/credits.html").render(
        static="/static", online=True, page="credits", page_title="Nguồn dữ liệu", catalog={"movies": []},
    )


@router.get("/api/genres")
def genres():
    return {"items": [{"key": key, "label": label} for key, label in filter_options()["genres"]]}

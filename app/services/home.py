"""Chuẩn bị danh mục và bản HTML dùng chung cho web, preview."""
from functools import lru_cache
from threading import Lock
from time import monotonic

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.catalog import ROOT, PICKS, SPOTLIGHT
from app.config import tmdb_token
from app.auth_dependencies import login_url, template_auth
from app.database import DataSourceError, active_source
from app.services.cache_service import TTLCache
from app.services.movie_service import home_movies, movie_catalog, movies_by_ids, total_movies
from app.services.recommendation_service import recommend_many, recommendation_label

templates = Environment(
    loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"])
)
templates.globals["tmdb_available"] = lambda: bool(tmdb_token())
templates.globals.update(auth=template_auth, login_url=login_url)
_home_cache = TTLCache(1, monotonic)
_home_lock = Lock()


def postgres_home_snapshot():
    snapshot = _home_cache.get("home")
    if snapshot is not None:
        return snapshot
    with _home_lock:
        snapshot = _home_cache.get("home")
        if snapshot is None:
            movies, with_neighbors, total = home_movies()
            data = _presentation(movies)
            if not data["featured"]:
                raise DataSourceError("PostgreSQL chưa có danh mục trình diễn.")
            labels = {id_: recommendation_label("collaborative" if id_ in with_neighbors else "genre_fallback")
                      for id_ in data["featured"]}
            snapshot = (data, labels, total)
            _home_cache.set("home", snapshot, 300)
    return snapshot


@lru_cache(maxsize=1)
def _local_home_catalog():
    return _presentation(movie_catalog().values())


def catalog():
    if active_source() == "postgres":
        return postgres_home_snapshot()[0]
    return _local_home_catalog()


def _presentation(source):
    movies = []
    for movie in source:
        if not movie["poster"]:
            continue
        movies.append({
            "id": movie["movieId"], "wide": movie["wide"], "title": movie["title"], "year": str(movie["year"] or ""),
            "genres": movie["genres"], "rating": round(movie["average_rating"], 2) if movie["rating_count"] else None,
            "count": movie["rating_count"],
            "lead": movie["lead"], "summary": movie["summary"],
        })
    movies.sort(key=lambda movie: (-movie["count"], movie["id"]))
    available = {movie["id"] for movie in movies}
    return {"movies": movies,
            "picks": {key: [id_ for id_ in ids if id_ in available] for key, ids in PICKS.items()},
            "featured": [id_ for id_ in SPOTLIGHT if id_ in available]}


def render_home(static_url="/static"):
    online = static_url == "/static"
    featured_labels = {}
    if online and active_source() == "postgres":
        data, featured_labels, total = postgres_home_snapshot()
    else:
        data = _local_home_catalog()
        total = total_movies() if online else len(data["movies"])
        if online:
            results = recommend_many(movies_by_ids(data["featured"]).values(), limit=1)
            for id_, result in results.items():
                source = result["source"]
                featured_labels[id_] = recommendation_label(source) if source != "unavailable" else "Xem gợi ý"
    return templates.get_template("pages/home.html").render(
        static=static_url, catalog=data, online=online, total_movies=total,
        featured_labels=featured_labels,
    )

"""Tải metadata bổ sung theo tmdbId; không tham gia truy vấn MovieLens."""
import json
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import cache
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.config import tmdb_token
from app.services.cache_service import TTLCache

API_BASE = "https://api.themoviedb.org/3"
IMAGE_BASE = "https://image.tmdb.org/t/p/"
TIMEOUT = 2.0
MAX_BODY = 1024 * 1024
MAX_IN_FLIGHT = 4
SUCCESS_TTL = 24 * 60 * 60


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Không chuyển tiếp Bearer sang URL khác.
        return None


def fetch_movie(tmdb_id, language, token):
    query = urlencode({"language": language, "append_to_response": "credits,videos",
                       "include_video_language": "vi,en"})
    request = Request(f"{API_BASE}/movie/{tmdb_id}?{query}",
                      headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    with build_opener(NoRedirect()).open(request, timeout=TIMEOUT) as response:
        body = response.read(MAX_BODY + 1)
    if len(body) > MAX_BODY:
        raise ValueError("TMDB response too large")
    return json.loads(body)


def text(value, limit=4000):
    return value.strip()[:limit] if isinstance(value, str) else ""


def image_url(path, size):
    if isinstance(path, str) and re.fullmatch(r"/[A-Za-z0-9_-]{1,128}\.(?:jpg|jpeg|png|webp)", path):
        return IMAGE_BASE + size + path
    return None


def objects(value):
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def names(value, key="name"):
    return list(dict.fromkeys(name for item in objects(value) if (name := text(item.get(key), 140))))[:12]


def normalize_movie(data):
    if not isinstance(data, dict):
        raise ValueError("Invalid TMDB response")
    credits = data.get("credits")
    credits = credits if isinstance(credits, dict) else {}
    videos = data.get("videos")
    videos = videos if isinstance(videos, dict) else {}
    trailers = [item for item in objects(videos.get("results"))
                if item.get("site") == "YouTube" and item.get("type") == "Trailer"
                and re.fullmatch(r"[A-Za-z0-9_-]{11}", text(item.get("key")))]
    trailer = max(trailers, key=lambda item: item.get("official") is True, default={})
    cast = []
    seen = set()
    for person in objects(credits.get("cast")):
        name = text(person.get("name"), 140)
        character = text(person.get("character"), 180)
        identity = person.get("id")
        identity = identity if isinstance(identity, int) else name
        if not name or identity in seen:
            continue
        seen.add(identity)
        cast.append({"name": name, "character": character, "image": image_url(person.get("profile_path"), "w185")})
        if len(cast) == 10:
            break
    runtime = data.get("runtime")
    date = text(data.get("release_date"), 20)
    return {
        "title": text(data.get("title"), 250), "original_title": text(data.get("original_title"), 250),
        "overview": text(data.get("overview")), "poster": image_url(data.get("poster_path"), "w500"),
        "backdrop": image_url(data.get("backdrop_path"), "w1280"),
        "runtime": runtime if type(runtime) is int and runtime > 0 else None,
        "release_date": date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else "",
        "countries": names(data.get("production_countries")), "genres": names(data.get("genres")),
        "directors": names([person for person in objects(credits.get("crew")) if person.get("job") == "Director"]),
        "production": names(data.get("production_companies")), "cast": cast,
        "trailer": text(trailer.get("key")), "official": trailer.get("official") is True,
    }


def retry_after(value, default):
    try:
        return max(1, int(value))
    except (ValueError, TypeError):
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return max(1, (date - datetime.now(timezone.utc)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return default


class TMDBService:
    def __init__(self, token, fetch=fetch_movie, clock=monotonic, capacity=384):
        self.token = token
        self.fetch = fetch
        self.clock = clock
        self.cache = TTLCache(capacity, clock)
        self.cooldown = 0
        self.in_flight = set()
        self.lock = Lock()

    def _failure(self, error):
        if isinstance(error, HTTPError):
            code = error.code
            retry_header = error.headers.get("Retry-After") if error.headers else None
            delay = retry_after(retry_header, 60)
            error.close()
            if code == 404:
                return "missing", 3600
            if code in (401, 403, 429, 503) or code >= 500 and retry_header:
                if code in (401, 403):
                    delay = max(delay, 300)
                with self.lock:
                    self.cooldown = max(self.cooldown, self.clock() + delay)
                return "unavailable", delay
        return "unavailable", 45

    def get(self, tmdb_id, language="vi-VN"):
        if type(tmdb_id) is not int or tmdb_id <= 0:
            return {"status": "missing"}
        if not self.token:
            return {"status": "disabled"}
        key = (tmdb_id, language)
        with self.lock:
            cached = self.cache.get(key)
            if cached is not None:
                return cached
            if self.clock() < self.cooldown:
                return {"status": "unavailable"}
            if key in self.in_flight or len(self.in_flight) >= MAX_IN_FLIGHT:
                return {"status": "busy"}
            self.in_flight.add(key)
        try:
            result, ttl = self._load(tmdb_id, language)
            self.cache.set(key, result, ttl)
            return result
        finally:
            with self.lock:
                self.in_flight.remove(key)

    def _load(self, tmdb_id, language):
        try:
            local = normalize_movie(self.fetch(tmdb_id, language, self.token))
        except (OSError, ValueError) as error:
            status, ttl = self._failure(error)
            return {"status": status}, ttl
        ttl = SUCCESS_TTL
        fields = ("title", "overview", "poster", "backdrop", "cast", "directors", "production",
                  "countries", "runtime", "release_date", "original_title", "genres")
        if language != "en-US" and (not all(local[field] for field in fields) or not local["official"]):
            try:
                english = normalize_movie(self.fetch(tmdb_id, "en-US", self.token))
                for field in fields:
                    local[field] = local[field] or english[field]
                if not local["trailer"] or english["official"] and not local["official"]:
                    local["trailer"] = english["trailer"]
            except (OSError, ValueError) as error:
                _, ttl = self._failure(error)
        del local["official"]
        return {"status": "ok", "metadata": local}, ttl


@cache
def tmdb_service():
    return TMDBService(tmdb_token())

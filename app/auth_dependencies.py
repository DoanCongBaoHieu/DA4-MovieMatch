"""Trạng thái xác thực theo request, chia sẻ với Jinja2 qua ContextVar."""
from contextvars import ContextVar
from dataclasses import dataclass
from urllib.parse import urlencode

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.database import DataSourceError
from app.personal_database import sso_enabled
from app.repositories.session_repository import valid_member
from app.security import auth_security as security


@dataclass
class AuthContext:
    member: dict | None = None
    token_hash: str | None = None
    csrf: str = ""
    next_url: str = "/"


_context = ContextVar("moviematch_auth", default=None)


def template_auth():
    return _context.get() or AuthContext()


def auth_context(request: Request):
    return getattr(request.state, "auth", AuthContext())


def require_member(request: Request):
    if getattr(request.state, "auth_unavailable", False):
        raise HTTPException(503, "Chưa thể xác minh phiên.")
    member = auth_context(request).member
    if member is None:
        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập.")
    return member


def login_url(next_url):
    return "/login?" + urlencode({"next": security.safe_next(next_url)})


async def auth_middleware(request, call_next):
    path = request.url.path
    if path.startswith("/static/") or path in {"/health", "/ready"} or (
        path.startswith("/api/") and path != "/api/auth/session" and not path.startswith("/api/library/")
    ):
        return await call_next(request)
    current = request.url
    context = AuthContext(next_url=security.safe_next(current.path + ("?" + current.query if current.query else "")))
    session_cookie = security.SSO_SESSION_COOKIE if sso_enabled() else security.SESSION_COOKIE
    cookie_hash = security.session_hash(request.cookies.get(security.cookie_name(request, session_cookie)))
    if cookie_hash:
        try:
            member = await run_in_threadpool(valid_member, cookie_hash)
            if member:
                context.member = {**member, "scope": security.member_scope(member["id"])}
                context.token_hash = cookie_hash
        except DataSourceError:
            # Trang công khai vẫn mở được, không cấp quyền khi không xác minh được phiên.
            request.state.auth_unavailable = True
    csrf_name = security.cookie_name(request, security.CSRF_COOKIE)
    csrf_cookie = request.cookies.get(csrf_name)
    if request.method in {"GET", "POST"} and ((path in {"/login", "/register"} and not sso_enabled()) or context.member):
        try:
            context.csrf = (csrf_cookie if security.valid_csrf(csrf_cookie, csrf_cookie, context.token_hash)
                            else security.new_csrf(context.token_hash))
        except DataSourceError:
            request.state.auth_unavailable = True
    request.state.auth = context
    marker = _context.set(context)
    try:
        response = await call_next(request)
    finally:
        _context.reset(marker)
    response.headers["Cache-Control"] = "no-store"
    if context.csrf and context.csrf != csrf_cookie and response.headers.get("content-type", "").startswith("text/html"):
        response.set_cookie(csrf_name, context.csrf, max_age=security.CSRF_TTL,
                            httponly=True, secure=security.secure_cookie(request), samesite="lax")
    return response

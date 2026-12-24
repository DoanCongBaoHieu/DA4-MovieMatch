"""Đăng nhập, đăng ký, kiểm tra phiên và đăng xuất bằng POST."""
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from app.auth_dependencies import auth_context, require_member
from app.database import DataSourceError
from app.personal_database import personal_connection, sso_enabled
from app.repositories.session_repository import revoke_session
from app.repositories.user_repository import lock_account
from app.security import auth_security as security
from app.security.auth_limits import allow_attempt
from app.services import auth_service
from app.services.home import templates

router = APIRouter()
MAX_FORM_BYTES = 16384


def auth_page(request, mode, *, values=None, errors=None, status=200, next_url=None):
    following = security.safe_next(next_url if next_url is not None else request.query_params.get("next"))
    return HTMLResponse(templates.get_template("pages/auth.html").render(
        static="/static", online=True, page="auth", page_title="Đăng ký" if mode == "register" else "Đăng nhập",
        catalog={"movies": []}, mode=mode, next_url=following, values=values or {}, errors=errors or {},
        csrf=auth_context(request).csrf, password_changed=mode == "login" and request.query_params.get("changed") == "1",
    ), status_code=status)


async def read_form(request):
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/x-www-form-urlencoded":
        raise HTTPException(415, "Định dạng biểu mẫu không được hỗ trợ.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_FORM_BYTES:
            raise HTTPException(413, "Biểu mẫu quá dài.")
        body.extend(chunk)
    try:
        return dict(parse_qsl(body.decode("utf-8"), keep_blank_values=True, max_num_fields=8, errors="strict"))
    except (UnicodeError, ValueError):
        raise HTTPException(400, "Biểu mẫu không hợp lệ.") from None


def check_csrf(request, form):
    origin = request.headers.get("origin")
    expected = f"{request.url.scheme}://{request.url.netloc}"
    csrf = request.cookies.get(security.cookie_name(request, security.CSRF_COOKIE))
    if (request.headers.get("sec-fetch-site") == "cross-site" or (origin and origin != expected)
            or not security.valid_csrf(csrf, form.get("csrf"), auth_context(request).token_hash)):
        raise HTTPException(403, "Phiên biểu mẫu không hợp lệ.")


async def authenticate(request, mode):
    if sso_enabled():
        raise HTTPException(404)
    form = await read_form(request)
    next_url = security.safe_next(form.get("next"))
    email = auth_service.normalize_email(form.get("email", ""))
    values = {"email": email[:254], "display_name": form.get("display_name", "")[:60], "remember": form.get("remember") == "on"}
    if getattr(request.state, "auth_unavailable", False):
        return auth_page(request, mode, values=values, status=503, next_url=next_url,
                         errors={"form": "Chưa thể xác thực lúc này. Vui lòng thử lại sau."})
    try:
        check_csrf(request, form)
    except HTTPException:
        return auth_page(request, mode, values=values, status=403, next_url=next_url,
                         errors={"form": "Phiên biểu mẫu đã hết hạn. Hãy thử gửi lại."})
    if auth_context(request).member:
        return RedirectResponse(next_url, status_code=303)
    address = request.client.host if request.client else "unknown"
    if not allow_attempt(mode, address, email[:254]):
        response = auth_page(request, mode, values=values, status=429, next_url=next_url,
                             errors={"form": "Bạn đã thử quá nhiều lần. Hãy đợi rồi thử lại."})
        response.headers["Retry-After"] = "900"
        return response
    remember = mode == "login" and values["remember"]
    try:
        if mode == "register":
            values, errors = auth_service.registration_data(form)
            if errors:
                return auth_page(request, mode, values=values, errors=errors, status=422, next_url=next_url)
            token = await run_in_threadpool(auth_service.register, values, form["password"],
                                            auth_context(request).token_hash)
            if not token:
                return auth_page(request, mode, values=values, status=409, next_url=next_url,
                                 errors={"email": "Email này đã được đăng ký. Bạn có thể đăng nhập."})
        else:
            token = await run_in_threadpool(auth_service.login, email, form.get("password", ""), remember,
                                            auth_context(request).token_hash)
            if not token:
                return auth_page(request, mode, values=values, errors={"password": auth_service.LOGIN_ERROR},
                                 status=401, next_url=next_url)
    except DataSourceError:
        return auth_page(request, mode, values=values, status=503, next_url=next_url,
                         errors={"form": "Chưa thể xác thực lúc này. Vui lòng thử lại sau."})
    response = RedirectResponse(next_url, status_code=303)
    response.set_cookie(security.cookie_name(request, security.SESSION_COOKIE), token,
                        max_age=security.session_lifetime(True) if remember else None,
                        httponly=True, secure=security.secure_cookie(request), samesite="lax")
    response.delete_cookie(security.cookie_name(request, security.CSRF_COOKIE),
                           secure=security.secure_cookie(request), httponly=True, samesite="lax")
    return response


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if auth_context(request).member:
        return RedirectResponse(security.safe_next(request.query_params.get("next")), status_code=303)
    if sso_enabled():
        from app.routers.sso import start
        return start(request)
    return auth_page(request, "login")


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    if auth_context(request).member:
        return RedirectResponse(security.safe_next(request.query_params.get("next")), status_code=303)
    if sso_enabled():
        from app.routers.sso import start
        return start(request, register=True)
    return auth_page(request, "register")


@router.post("/login")
async def login(request: Request):
    return await authenticate(request, "login")


@router.post("/register")
async def register(request: Request):
    return await authenticate(request, "register")


@router.post("/logout")
async def logout(request: Request, member=Depends(require_member)):
    check_csrf(request, await read_form(request))
    token_hash = auth_context(request).token_hash
    if sso_enabled():
        def revoke():
            with personal_connection(member["id"], write=True) as connection:
                lock_account(connection, member["id"])
                revoke_session(connection, token_hash)
        await run_in_threadpool(revoke)
    else:
        await run_in_threadpool(auth_service.logout, token_hash)
    response = RedirectResponse("/", status_code=303)
    session_cookies = (security.SSO_SESSION_COOKIE, security.SSO_FLOW_COOKIE) if sso_enabled() else (security.SESSION_COOKIE,)
    for cookie in (*session_cookies, security.CSRF_COOKIE):
        response.delete_cookie(security.cookie_name(request, cookie),
                               secure=security.secure_cookie(request), httponly=True, samesite="lax")
    return response


@router.get("/api/auth/session")
def session_state(request: Request):
    if getattr(request.state, "auth_unavailable", False):
        raise HTTPException(503, "Chưa thể xác minh phiên.")
    member = auth_context(request).member
    return {"scope": member["scope"] if member else None}

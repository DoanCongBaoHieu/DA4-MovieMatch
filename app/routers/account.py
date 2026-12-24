"""Hồ sơ tài khoản và avatar riêng tư của thành viên."""
from urllib.parse import unquote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from app.auth_dependencies import auth_context, login_url, require_member
from app.personal_database import sso_enabled
from app.repositories.avatar_repository import avatar_image
from app.routers.auth import check_csrf, read_form
from app.security import auth_security as security
from app.security.auth_limits import allow_attempt
from app.services.auth_service import display_name
from app.services.avatar_service import AvatarError, MAX_UPLOAD, encode_avatar
from app.services.home import templates
from app.services.profile_service import ProfileError, change_password, update_profile
from app.services.library_service import SECTIONS

router = APIRouter()


def render_account(request, member, *, section="profile", error="", status=200):
    return HTMLResponse(templates.get_template("pages/account.html").render(
        static="/static", online=True, page="account", page_title="Quản lý tài khoản",
        catalog={"movies": []}, member=member, section=section, error=error,
        sso_enabled=sso_enabled(), saved=request.query_params.get("saved") == "1", library_sections=SECTIONS,
    ), status_code=status)


@router.get("/account", response_class=HTMLResponse)
def account(request: Request):
    member = auth_context(request).member
    if getattr(request.state, "auth_unavailable", False):
        raise HTTPException(503, "Chưa thể xác minh phiên.")
    if not member:
        return RedirectResponse(login_url("/account"), status_code=303)
    view = request.query_params.get("view")
    section = view if view in {*SECTIONS, "security", "preferences"} else "profile"
    return render_account(request, member, section=section)


@router.get("/account/avatar")
def get_avatar(version: UUID, member=Depends(require_member)):
    content = avatar_image(member["id"], version)
    if not content:
        raise HTTPException(404, "Không tìm thấy ảnh đại diện.")
    return Response(content, media_type="image/webp", headers={"X-Content-Type-Options": "nosniff"})


@router.post("/account/profile")
async def profile(request: Request, member=Depends(require_member)):
    upload = request.headers.get("content-type") == "application/octet-stream"
    image = None
    try:
        if upload:
            check_csrf(request, {"csrf": request.headers.get("x-csrf")})
            name = display_name(unquote(request.headers.get("x-profile-name", ""), errors="strict"))
            if name is None:
                raise ProfileError("Nhập tên hiển thị từ 1 đến 60 ký tự.")
            try:
                crop = tuple(float(value) for value in request.headers.get("x-avatar-crop", "").split(","))
                if len(crop) != 3:
                    raise ValueError
            except ValueError:
                raise AvatarError("Vùng cắt ảnh không hợp lệ.") from None
            raw = bytearray()
            async for chunk in request.stream():
                if len(raw) + len(chunk) > MAX_UPLOAD:
                    raise HTTPException(413, "Chọn ảnh có dung lượng tối đa 5 MB.")
                raw.extend(chunk)
            image = await run_in_threadpool(encode_avatar, raw, crop)
            remove = False
        else:
            form = await read_form(request)
            check_csrf(request, form)
            name = display_name(form.get("display_name", ""))
            remove = form.get("remove_avatar") == "1"
            if name is None:
                raise ProfileError("Nhập tên hiển thị từ 1 đến 60 ký tự.")
        version = await run_in_threadpool(update_profile, member, auth_context(request).token_hash, name, image, remove)
    except (ProfileError, AvatarError) as error:
        return JSONResponse({"detail": str(error)}, status_code=422)
    except UnicodeError:
        return JSONResponse({"detail": "Tên hiển thị không hợp lệ."}, status_code=422)
    return JSONResponse({"saved": True, "display_name": name, "initial": name[0].upper(),
                         "avatar_url": f"/account/avatar?version={version}" if version else None})


@router.post("/account/password")
async def password(request: Request, member=Depends(require_member)):
    if sso_enabled():
        raise HTTPException(404)
    form = await read_form(request)
    check_csrf(request, form)
    address = request.client.host if request.client else "unknown"
    if not allow_attempt("password", address, str(member["id"])):
        response = render_account(request, member, section="security", status=429,
                                  error="Bạn đã thử quá nhiều lần. Hãy thử lại sau.")
        response.headers["Retry-After"] = "900"
        return response
    try:
        await run_in_threadpool(change_password, member, auth_context(request).token_hash,
                                form.get("current", ""), form.get("new", ""), form.get("confirm", ""))
    except ProfileError as error:
        return render_account(request, member, section="security", error=str(error), status=422)
    response = RedirectResponse("/login?next=%2Faccount&changed=1", status_code=303)
    for name in (security.SESSION_COOKIE, security.CSRF_COOKIE):
        response.delete_cookie(security.cookie_name(request, name), secure=security.secure_cookie(request),
                               httponly=True, samesite="lax")
    return response

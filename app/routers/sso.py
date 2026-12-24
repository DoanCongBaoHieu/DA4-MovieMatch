"""MovieMatch OIDC routes. Logout only revokes the MovieMatch session."""
from base64 import urlsafe_b64decode, urlsafe_b64encode
from hmac import compare_digest
import json
import logging
from secrets import token_urlsafe
from time import time
from urllib.parse import urlsplit

from authlib.integrations.base_client.errors import OAuthError
from authlib.oauth2.rfc6749 import OAuth2Error
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from joserfc.errors import JoseError
from requests import RequestException

from app.auth_dependencies import auth_context, require_member
from app.database import DataSourceError
from app.personal_database import check_personal_schema, sso_enabled
from app.repositories.sso_repository import open_session
from app.routers.auth import logout as app_logout
from app.security import auth_security as security
from app.services import sso_service

router = APIRouter(prefix="/auth/sso")
FLOW_TTL = 600
_log = logging.getLogger(__name__)
PRIVATE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


def enabled():
    if not sso_enabled():
        raise HTTPException(404)


def cookie_options(request):
    return {"httponly": True, "secure": security.secure_cookie(request), "samesite": "lax"}


def pack_flow(flow):
    data = urlsafe_b64encode(json.dumps(flow, separators=(",", ":")).encode()).decode()
    return data + "." + security.signature("moviematch-oidc:" + data)


def unpack_flow(request):
    cookie = request.cookies.get(security.cookie_name(request, security.SSO_FLOW_COOKIE), "")
    if len(cookie) > 3500:
        raise ValueError("Invalid flow")
    data, digest = cookie.rsplit(".", 1)
    if not compare_digest(digest, security.signature("moviematch-oidc:" + data)):
        raise ValueError("Invalid flow")
    flow = json.loads(urlsafe_b64decode(data))
    if not 0 <= time() - flow["issued"] <= FLOW_TTL:
        raise ValueError("Expired flow")
    states = request.query_params.getlist("state")
    if len(states) != 1 or not states[0].isascii() or not compare_digest(states[0], flow["state"]):
        raise ValueError("Invalid state")
    return flow


@router.get("/login", dependencies=[Depends(enabled)])
def login(request: Request):
    return start(request)


def start(request: Request, *, register=False):
    following = security.safe_next(request.query_params.get("next"))
    if auth_context(request).member:
        return RedirectResponse(following, status_code=303, headers=PRIVATE)
    try:
        config = sso_service.provider()
        target = urlsplit(config.redirect_uri)
        if request.url.netloc != target.netloc or request.url.scheme != target.scheme:
            raise sso_service.SSOConfigurationError("Mở ứng dụng bằng địa chỉ đã cấu hình cho đăng nhập.")
        security.csrf_secret()
        check_personal_schema()
        flow = {"state": token_urlsafe(32), "nonce": token_urlsafe(32), "verifier": token_urlsafe(48),
                "issued": int(time()), "next": following}
        location = sso_service.authorization_url(
            config, state=flow["state"], nonce=flow["nonce"], verifier=flow["verifier"],
        )
        if register:
            location = sso_service.registration_url(location)
    except (sso_service.SSOConfigurationError, DataSourceError) as error:
        _log.warning("Cấu hình MovieMatch SSO: %s", error)
        raise HTTPException(503, "Đăng nhập chưa sẵn sàng. Vui lòng thử lại sau.", headers=PRIVATE) from None
    except (RequestException, ValueError, TypeError, KeyError, JoseError, OAuth2Error, OAuthError) as error:
        _log.warning("Không thể bắt đầu MovieMatch SSO (%s).", type(error).__name__)
        raise HTTPException(503, "Đăng nhập chưa sẵn sàng. Vui lòng thử lại sau.", headers=PRIVATE) from None
    response = RedirectResponse(location, status_code=303, headers=PRIVATE)
    response.set_cookie(security.cookie_name(request, security.SSO_FLOW_COOKIE), pack_flow(flow),
                        max_age=FLOW_TTL, **cookie_options(request))
    return response


@router.get("/callback", dependencies=[Depends(enabled)])
def callback(request: Request):
    try:
        flow = unpack_flow(request)
        codes = request.query_params.getlist("code")
        if "error" in request.query_params or len(codes) != 1 or not 0 < len(codes[0]) <= 2048:
            raise ValueError("Invalid authorization result")
        config = sso_service.provider()
        identity = sso_service.exchange(config, codes[0], flow["verifier"], flow["nonce"])
        token, ttl = open_session(identity, auth_context(request).token_hash)
    except (sso_service.SSOConfigurationError, DataSourceError, RequestException) as error:
        _log.warning("MovieMatch không thể hoàn tất SSO (%s).", type(error).__name__)
        response = JSONResponse({"detail": "Đăng nhập chưa sẵn sàng."}, status_code=503, headers=PRIVATE)
    except (ValueError, TypeError, KeyError, OverflowError, JoseError, OAuthError, OAuth2Error) as error:
        _log.warning("MovieMatch callback rejected (%s).", type(error).__name__)
        response = JSONResponse({"detail": "Không thể hoàn tất đăng nhập. Hãy bắt đầu lại."},
                                status_code=400, headers=PRIVATE)
    else:
        response = RedirectResponse(security.safe_next(flow["next"]), status_code=303, headers=PRIVATE)
        response.set_cookie(security.cookie_name(request, security.SSO_SESSION_COOKIE), token,
                            max_age=ttl, **cookie_options(request))
        response.delete_cookie(security.cookie_name(request, security.CSRF_COOKIE), **cookie_options(request))
    response.delete_cookie(security.cookie_name(request, security.SSO_FLOW_COOKIE), **cookie_options(request))
    return response


@router.get("/me", dependencies=[Depends(enabled)])
def me(member=Depends(require_member)):
    return JSONResponse({"id": str(member["id"]), "display_name": member["display_name"],
                         "email": member["email"]}, headers=PRIVATE)


@router.post("/logout", dependencies=[Depends(enabled)])
async def logout(request: Request, member=Depends(require_member)):
    return await app_logout(request, member)


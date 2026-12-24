"""Tiện ích bảo mật cho phiên xác thực MovieMatch."""
from functools import cache
from hashlib import sha256
import hmac
import re
from secrets import token_urlsafe
from time import time
from urllib.parse import unquote, urlsplit

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import setting
from app.database import DataSourceError

SESSION_COOKIE = "moviematch_session"
SSO_SESSION_COOKIE = "moviematch_sso_session"
SSO_FLOW_COOKIE = "moviematch_sso_flow"
CSRF_COOKIE = "moviematch_csrf"
CSRF_TTL = 2 * 60 * 60
_hasher = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1, type=Type.ID)
_session_pattern = re.compile(r"[A-Za-z0-9_-]{43}")
_csrf_pattern = re.compile(r"([0-9]{1,12})\.([A-Za-z0-9_-]{32})\.([0-9a-f]{64})")


def session_lifetime(remember):
    return 30 * 86400 if remember else 12 * 3600


def session_hash(token):
    return sha256(token.encode("ascii")).hexdigest() if _session_pattern.fullmatch(token or "") else None


def hash_password(password):
    return _hasher.hash(password)


def check_password(encoded, password):
    try:
        return _hasher.verify(encoded, password)
    except (InvalidHashError, VerificationError):
        return False


@cache
def dummy_password_hash():
    return hash_password(token_urlsafe(32))


@cache
def csrf_secret():
    secret = setting("AUTH_CSRF_SECRET")
    if len(secret) < 32:
        raise DataSourceError("Cấu hình xác thực chưa sẵn sàng.")
    return secret


def signature(text):
    return hmac.new(csrf_secret().encode(), text.encode(), "sha256").hexdigest()


def member_scope(user_id):
    return signature(f"browser-scope:{user_id}")[:32]


def new_csrf(binding, now=None):
    data = f"{int(time() if now is None else now)}.{token_urlsafe(24)}"
    return data + "." + signature(f"csrf:{binding or 'guest'}:{data}")


def valid_csrf(cookie, submitted, binding, now=None):
    match = _csrf_pattern.fullmatch(submitted or "")
    if not match or not _csrf_pattern.fullmatch(cookie or "") or not hmac.compare_digest(cookie, submitted):
        return False
    stamp, nonce, digest = match.groups()
    at = time() if now is None else now
    return (0 <= at - int(stamp) <= CSRF_TTL
            and hmac.compare_digest(digest, signature(f"csrf:{binding or 'guest'}:{stamp}.{nonce}")))


def safe_next(value):
    if not value or len(value) > 1000:
        return "/"
    decoded = unquote(unquote(value))
    if not decoded.startswith("/") or decoded.startswith("//") or "\\" in decoded or any(ord(c) < 32 for c in decoded):
        return "/"
    try:
        url = urlsplit(decoded)
    except ValueError:
        return "/"
    allowed = {"/", "/explore", "/preferences", "/credits", "/account"}
    if url.scheme or url.netloc or not (url.path in allowed or re.fullmatch(r"/(?:movies|recommendations)/[0-9]+", url.path)):
        return "/"
    return value if value.startswith("/") else "/"


def secure_cookie(request):
    return (request.url.scheme == "https" or setting("APP_ENV", "development").casefold() in {"production", "prod"}
            or request.url.hostname not in {"127.0.0.1", "localhost", "::1"})


def cookie_name(request, name):
    return "__Host-" + name if secure_cookie(request) else name

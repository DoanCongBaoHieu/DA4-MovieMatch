"""Supabase OAuth 2.1 / OIDC confidential client; tokens remain server-side."""
from dataclasses import dataclass
from functools import lru_cache
import re
from threading import Lock
from time import monotonic, time
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import UUID

import requests
from authlib.integrations.requests_client import OAuth2Session
from authlib.oidc.core import CodeIDToken
from joserfc import jwt
from joserfc.jwk import KeySet

from app.config import setting
from app.services.auth_service import display_name

ALGORITHMS = ("RS256", "ES256", "ES384", "ES512")
CALLBACK_PATH = "/auth/sso/callback"


class SSOConfigurationError(ValueError):
    pass


@dataclass(frozen=True)
class Provider:
    issuer: str
    client_id: str
    secret: str
    redirect_uri: str


def provider():
    names = ("SUPABASE_URL", "SSO_CLIENT_ID", "SSO_CLIENT_SECRET", "SSO_REDIRECT_URI",
             "SUPABASE_DATABASE_URL")
    values = {name: setting(name) for name in names}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise SSOConfigurationError("Thiếu cấu hình: " + ", ".join(missing))
    base = urlsplit(values["SUPABASE_URL"])
    redirect = urlsplit(values["SSO_REDIRECT_URI"])
    if (base.scheme != "https" or not base.hostname or base.path not in {"", "/"}
            or base.username or base.password or base.query or base.fragment):
        raise SSOConfigurationError("SUPABASE_URL phải là địa chỉ HTTPS của dự án.")
    if (not redirect.hostname or redirect.username or redirect.password or redirect.query or redirect.fragment
            or redirect.path != CALLBACK_PATH or not (
                redirect.scheme == "https" or redirect.scheme == "http" and redirect.hostname == "localhost"
            )):
        raise SSOConfigurationError("SSO_REDIRECT_URI không hợp lệ.")
    return Provider(values["SUPABASE_URL"].rstrip("/") + "/auth/v1", values["SSO_CLIENT_ID"],
                    values["SSO_CLIENT_SECRET"], values["SSO_REDIRECT_URI"])


@lru_cache(maxsize=12)
def _document(url, time_bucket):
    response = requests.get(url, timeout=5, allow_redirects=False)
    if response.status_code != 200:
        raise SSOConfigurationError("Không thể đọc cấu hình đăng nhập.")
    document = response.json()
    if not isinstance(document, dict):
        raise SSOConfigurationError("Cấu hình đăng nhập không hợp lệ.")
    return document


_jwks_lock = Lock()


def metadata(config):
    issuer = config.issuer
    document = _document(issuer + "/.well-known/openid-configuration", int(monotonic() // 600))
    if (document.get("issuer") != issuer
            or document.get("authorization_endpoint") != issuer + "/oauth/authorize"
            or document.get("token_endpoint") != issuer + "/oauth/token"
            or document.get("jwks_uri") != issuer + "/.well-known/jwks.json"
            or "S256" not in document.get("code_challenge_methods_supported", [])
            or "client_secret_basic" not in document.get("token_endpoint_auth_methods_supported", [])
            or not set(ALGORITHMS).intersection(document.get("id_token_signing_alg_values_supported", []))):
        raise SSOConfigurationError("Cấu hình OIDC của cổng đăng nhập không tương thích.")
    return document


def keys_for(metadata):
    with _jwks_lock:
        document = _document(metadata["jwks_uri"], int(monotonic() // 300))
        keys = [key for key in document.get("keys", [])
                if key.get("kty") in {"EC", "RSA"} and key.get("use", "sig") == "sig"]
        if not keys:
            raise SSOConfigurationError("Cổng đăng nhập chưa có khóa ký OIDC bất đối xứng.")
        return KeySet.import_key_set({"keys": keys})


def _client(config):
    return OAuth2Session(
        config.client_id, config.secret, redirect_uri=config.redirect_uri, scope="openid email profile",
        token_endpoint_auth_method="client_secret_basic", code_challenge_method="S256",
    )


def authorization_url(config, *, state, nonce, verifier):
    document = metadata(config)
    keys_for(document)
    with _client(config) as client:
        url, _ = client.create_authorization_url(
            document["authorization_endpoint"], state=state, nonce=nonce, code_verifier=verifier,
        )
    return url


def registration_url(authorize_url):
    # Reuse the pending request issued by Supabase; portal sign-up resumes consent.
    response = requests.get(authorize_url, timeout=5, allow_redirects=False)
    target = urlsplit(response.headers.get("Location", ""))
    ids = parse_qs(target.query, keep_blank_values=True).get("authorization_id", [])
    if (response.status_code not in {302, 303, 307, 308} or target.path != "/oauth/consent"
            or not target.hostname or target.username or target.password or target.fragment
            or not (target.scheme == "https" or target.scheme == "http" and target.hostname == "localhost")
            or len(ids) != 1 or not re.fullmatch(r"[A-Za-z0-9_+-]{1,128}", ids[0])):
        raise SSOConfigurationError("HIEU ID không trả về yêu cầu cấp quyền hợp lệ.")
    return target._replace(path="/register", query=urlencode({"authorization_id": ids[0]})).geturl()


def verified_identity(tokens, config, document, nonce):
    keys = keys_for(document)
    algorithms = [alg for alg in ALGORITHMS if alg in document["id_token_signing_alg_values_supported"]]
    id_token = jwt.decode(tokens["id_token"], keys, algorithms=algorithms)
    id_claims = CodeIDToken(
        id_token.claims, id_token.header, options={"iss": {"value": config.issuer}},
        params={"client_id": config.client_id, "nonce": nonce, "access_token": tokens["access_token"]},
    )
    id_claims = id_token.claims
    if id_claims.get("iss") != config.issuer:
        raise ValueError("Invalid issuer")
    if id_claims.get("nonce") != nonce:
        raise ValueError("Invalid nonce")
    if not isinstance(id_claims.get("exp"), (int, float)) or id_claims["exp"] <= time():
        raise ValueError("Expired ID token")
    aud = id_claims["aud"]
    if aud != config.client_id and aud != [config.client_id]:
        raise ValueError("Invalid ID token audience")
    if not isinstance(id_claims.get("email"), str):
        raise ValueError("Verified email required")
    email = id_claims["email"]
    name = id_claims.get("name")
    profile = id_claims.get("user_metadata")
    if not name and isinstance(profile, dict):
        name = profile.get("full_name")
    return (
        UUID(id_claims["sub"]), email,
        (display_name(name) if isinstance(name, str) else None) or "Thành viên",
        id_claims["exp"],
    )


def exchange(config, code, verifier, nonce):
    document = metadata(config)
    with _client(config) as client:
        tokens = client.fetch_token(document["token_endpoint"], code=code, code_verifier=verifier,
                                    timeout=8, allow_redirects=False)
    return verified_identity(tokens, config, document, nonce)


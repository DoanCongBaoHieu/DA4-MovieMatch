import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.security import auth_security as security
from app.security import auth_limits
from app.services.auth_service import registration_data
from app.auth_dependencies import auth_middleware
from starlette.requests import Request
from starlette.responses import HTMLResponse


class AuthSecurityTests(unittest.TestCase):
    def test_attempt_limits_are_bounded_and_distinguish_registration(self):
        with patch.dict(auth_limits._attempts, clear=True):
            self.assertTrue(all(auth_limits.allow_attempt("login", "test-ip", "test-user") for _ in range(8)))
            self.assertFalse(auth_limits.allow_attempt("login", "test-ip", "test-user"))
            self.assertTrue(all(auth_limits.allow_attempt("register", "test-ip", "test-user") for _ in range(12)))
            self.assertFalse(auth_limits.allow_attempt("register", "test-ip", "test-user"))

    def test_no_session_lookup_or_cookie_for_guest_movie_page(self):
        request = Request({"type": "http", "method": "GET", "path": "/movies/1", "query_string": b"",
                           "headers": [], "scheme": "http", "server": ("127.0.0.1", 8000)})
        async def serve(current):
            self.assertIsNone(current.state.auth.member)
            return HTMLResponse("Public movie")

        with patch("app.auth_dependencies.valid_member") as lookup:
            response = asyncio.run(auth_middleware(request, serve))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("set-cookie", response.headers)
        lookup.assert_not_called()

    def test_https_uses_host_prefixed_secure_cookies(self):
        request = SimpleNamespace(url=SimpleNamespace(scheme="https", hostname="movie.example"))
        self.assertTrue(security.secure_cookie(request))
        self.assertEqual(security.cookie_name(request, security.SESSION_COOKIE), "__Host-moviematch_session")
    def test_next_only_permits_local_pages(self):
        self.assertEqual(security.safe_next("/explore?q=toy+story"), "/explore?q=toy+story")
        for url in ("https://example.invalid", "//example.invalid", "/\\example.invalid",
                    "/%2Fexample.invalid", "/%252fexample.invalid", "/login", "/api/movies", "/%0d"):
            with self.subTest(url=url):
                self.assertEqual(security.safe_next(url), "/")

    def test_csrf_is_bound_to_session_and_expires(self):
        with patch.object(security, "csrf_secret", return_value="test" * 16):
            token = security.new_csrf("session-a", now=100)
            self.assertTrue(security.valid_csrf(token, token, "session-a", now=101))
            self.assertFalse(security.valid_csrf(token, token, "session-b", now=101))
            self.assertFalse(security.valid_csrf(token, token + "x", "session-a", now=101))
            self.assertFalse(security.valid_csrf(token, token, "session-a", now=100 + security.CSRF_TTL + 1))

    def test_argon2id_and_session_lifetime(self):
        password = "Cụm mật khẩu kiểm thử đủ dài 2026"
        private = security.hash_password(password)
        self.assertTrue(private.startswith("$argon2id$"))
        self.assertTrue(security.check_password(private, password))
        self.assertFalse(security.check_password(private, "incorrect"))
        self.assertGreater(security.session_lifetime(True), security.session_lifetime(False))

    def test_registration_normalizes_email_without_trimming_password(self):
        password = "  một chuỗi kiểm thử đủ dài  "
        values, errors = registration_data({
            "email": "  HIEU@example.org  ", "display_name": " Hiếu ",
            "password": password, "confirm": password,
        })
        self.assertFalse(errors)
        self.assertEqual(values, {"email": "hieu@example.org", "display_name": "Hiếu"})
        for invalid in ("short", "passwordpassword", "x" * 129):
            _, errors = registration_data({**values, "password": invalid, "confirm": invalid})
            self.assertIn("password", errors)

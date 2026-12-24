"""Chính sách HTTP cho tài nguyên tĩnh và phản hồi công khai."""
from pathlib import PurePosixPath

from starlette.middleware.gzip import GZipMiddleware
from starlette.staticfiles import StaticFiles


class CachedStaticFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code in {200, 206, 304}:
            # CSS/JS chưa có tên theo nội dung: xác thực lại bằng ETag.
            persistent = path.startswith(("images/", "fonts/"))
            response.headers["Cache-Control"] = "public, max-age=3600" if persistent else "public, max-age=0, must-revalidate"
        return response


class PublicCompression:
    def __init__(self, app):
        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=1024, compresslevel=3)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        headers = dict(scope["headers"])
        if path.startswith("/static/"):
            compress = PurePosixPath(path).suffix in {".css", ".js", ".svg", ".ttf"}
        else:
            # Không nén trang có phiên hoặc những endpoint chứa token CSRF.
            compress = b"cookie" not in headers and not path.startswith(
                ("/login", "/register", "/logout", "/auth/sso", "/account", "/api/auth", "/api/library"))
        handler = self.gzip if compress and b"range" not in headers else self.app
        return await handler(scope, receive, send)

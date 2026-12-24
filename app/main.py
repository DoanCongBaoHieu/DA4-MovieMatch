"""Khởi tạo ứng dụng và đăng ký các tuyến MovieMatch."""
import logging

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from app.catalog import ROOT
from app.auth_dependencies import auth_middleware
from app.database import DataSourceError
from app.web_delivery import CachedStaticFiles, PublicCompression
from app.routers.home import router
from app.routers.movies import router as movies_router
from app.routers.recommendations import router as recommendations_router
from app.routers.preferences import router as preferences_router
from app.routers.auth import router as auth_router
from app.routers.account import router as account_router
from app.routers.sso import router as sso_router
from app.routers.library import router as library_router

from app.routers.home import health as health, home as home
from app.services.home import catalog as catalog, render_home as render_home
from app.services.home import templates

app = FastAPI(title="MovieMatch", version="0.1.0")
app.mount("/static", CachedStaticFiles(directory=ROOT / "static"), name="static")
app.include_router(router)
app.include_router(movies_router)
app.include_router(recommendations_router)
app.include_router(preferences_router)
app.include_router(auth_router)
app.include_router(sso_router)
app.include_router(account_router)
app.include_router(library_router)
app.middleware("http")(auth_middleware)
app.add_middleware(PublicCompression)


@app.exception_handler(DataSourceError)
async def data_source_error(request: Request, error: DataSourceError):
    logging.getLogger(__name__).warning("Yêu cầu nguồn dữ liệu chưa sẵn sàng (%s).", type(error).__name__)
    message = "Nguồn dữ liệu chưa sẵn sàng. Vui lòng thử lại sau."
    if request.url.path.startswith("/api/") or request.url.path == "/ready":
        return JSONResponse({"detail": message}, status_code=503)
    document = templates.get_template("pages/explore.html").render(
        static="/static", online=True, explore=True, catalog={"movies": []}, failed=True,
    )
    return HTMLResponse(document, status_code=503)

"""App factory: `uvicorn app.main:create_app --factory` (TRD §4)."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from .api import (
    advisor, auth, consents, debts, documents, financing, forecasts, health, lender, market, news, profiles,
    scenarios, seasons, suppliers, transactions,
)
from .config import get_settings
from .core.errors import install_error_handlers
from .core.logging import configure_logging
from .core.middleware import CSRF_HEADER, install_middleware

API_V1 = "/api/v1"


class SPAStaticFiles(StaticFiles):
    """Serves the built React app; unknown non-API paths fall back to
    index.html so client-side routes survive a reload. A missing FILE is a 404.
    Browsers keep the files, so a second visit asks the server for almost nothing (SUG-86)."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        path = path.replace("\\", "/")  # Starlette gives the path with the system's separator
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404 or path.startswith("api") or "." in path.rsplit("/", 1)[-1]:
                raise
            path, response = "index.html", await super().get_response("index.html", scope)
        if path.startswith("assets/"):  # the file name changes with its content
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif path.startswith(("photos/", "howto/", "brand/")):
            response.headers["Cache-Control"] = "public, max-age=3600, stale-while-revalidate=86400"
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.is_production and len(settings.SECRET_SALT) < 16:
        # an empty salt makes the IP hashes in audit_logs trivially reversible (Security §5)
        raise RuntimeError("Set SECRET_SALT (32+ random hex characters) before starting in production")
    configure_logging(settings.LOG_LEVEL)

    app = FastAPI(
        title="Bonik Bondhu API",
        version="0.1.0",
        openapi_url=f"{API_V1}/openapi.json" if not settings.is_production else None,
        docs_url=f"{API_V1}/docs" if not settings.is_production else None,
        redoc_url=None,
    )
    install_error_handlers(app)
    install_middleware(app, settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", CSRF_HEADER],
    )

    from .api import applicant
    for router in (applicant.router, health.router, auth.router, profiles.router, transactions.router, suppliers.router,
                   suppliers.concentration_router, debts.router, seasons.router, forecasts.router,
                   financing.router, scenarios.router, news.router, market.router, consents.router, lender.router,
                   documents.router, advisor.router):
        app.include_router(router, prefix=API_V1)

    if settings.NEWS_FETCH_HOURS > 0:
        from .news_feed import start_daily
        start_daily(settings.NEWS_FETCH_HOURS)

    dist = settings.frontend_dist_path
    if (dist / "index.html").is_file():
        app.mount("/", SPAStaticFiles(directory=dist, html=True), name="spa")

    return app

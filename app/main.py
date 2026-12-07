"""FastAPI entrypoint.

Run with:
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from . import __version__
from .api.docs_page import render_docs_html
from .api.limits import SlidingWindowLimiter
from .api.routes import router
from .config import Settings


def create_app(service=None) -> FastAPI:
    """App factory; tests inject a pre-built service."""
    settings = service.settings if service is not None else Settings.from_env()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        current = getattr(app.state, "service", None)
        if current is not None:
            current.close()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "LangGraph 多智能体求职助手：岗位描述解析、简历抽取、匹配评分、"
            "简历改写、质检返工。"
        ),
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )

    origins = [item.strip() for item in os.environ.get("CORS_ORIGINS", "*").split(",")]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin for origin in origins if origin] or ["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.service = service
    app.state.settings = settings
    app.include_router(router, prefix=settings.api_prefix)

    demo_limiter = (
        SlidingWindowLimiter(settings.demo_rate_limit)
        if settings.demo_rate_limit > 0 and not settings.require_access_code
        else None
    )

    @app.middleware("http")
    async def guard_requests(request, call_next):
        length = request.headers.get("content-length")
        if length:
            try:
                too_large = int(length) > settings.max_request_bytes
            except ValueError:
                too_large = False
            if too_large:
                return JSONResponse(
                    status_code=413, content={"detail": "请求体过大"}
                )
        if (
            demo_limiter is not None
            and request.method == "POST"
            and request.url.path.endswith("/analyze")
        ):
            client = request.client.host if request.client else "unknown"
            if not demo_limiter.allow(client):
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": f"演示站点每小时最多分析 {settings.demo_rate_limit} 次，请稍后再试"
                    },
                )
        return await call_next(request)

    @app.get("/", include_in_schema=False)
    def root() -> HTMLResponse:
        """Chinese console: status, analyze form and endpoint reference."""
        return HTMLResponse(render_docs_html(settings))

    @app.get("/docs", include_in_schema=False)
    def docs() -> HTMLResponse:
        return HTMLResponse(render_docs_html(settings))

    @app.get("/health", tags=["服务"], summary="健康检查")
    def health() -> dict:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": __version__,
            "offline": settings.offline,
            "llm_configured": settings.has_llm_credentials,
            "human_in_the_loop": settings.human_in_the_loop,
            "max_revisions": settings.max_revisions,
            "auth_required": settings.require_access_code,
            "daily_quota": settings.daily_quota if settings.require_access_code else 0,
            "demo_rate_limit": settings.demo_rate_limit,
        }

    return app


app = create_app()
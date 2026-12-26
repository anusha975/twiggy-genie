from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.routing import Route

from app.api import auth, cart, chat, eval as eval_api, orders, restaurants, users
from app.config import get_settings
from app.database import Base, get_engine, get_session_factory
from app.guardrails.exceptions import GuardrailViolation
from app.mcp_server.server import build_mcp_asgi_app, create_mcp_server
import app.models  # noqa: F401
from app.models.catalog import Restaurant
from app.services.seed import seed_catalog


def create_app() -> FastAPI:
    settings = get_settings()
    mcp_server = create_mcp_server()
    mcp_asgi = build_mcp_asgi_app(mcp_server)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        engine = get_engine()
        Base.metadata.create_all(bind=engine)
        db = get_session_factory()()
        try:
            if db.query(Restaurant).count() == 0:
                seed_catalog(db, settings.dataset_dir)
        finally:
            db.close()

        # Start FastMCP Streamable HTTP session manager inside app lifespan
        async with mcp_server.session_manager.run():
            yield

    application = FastAPI(
        title="Twiggy Genie API",
        version="1.0.0",
        description="Commerce API, Guardrails, MCP Server (/mcp), and LangGraph AI Agent for Twiggy Genie.",
        lifespan=lifespan,
    )
    application.state.mcp_server = mcp_server

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(GuardrailViolation)
    async def _guardrail_handler(_request: Request, exc: GuardrailViolation) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content=exc.to_dict())

    @application.get("/", tags=["health"])
    def root() -> dict:
        return {"status": "ok", "app": settings.app_name}

    @application.get("/health", tags=["health"])
    def health() -> dict:
        return {
            "status": "ok",
            "app": settings.app_name,
            "llm_provider": settings.resolved_llm_provider(),
            "is_real_llm": settings.is_real_llm(),
        }

    application.include_router(auth.router)
    application.include_router(eval_api.router)
    application.include_router(users.router)
    application.include_router(restaurants.router)
    application.include_router(cart.router)
    application.include_router(orders.router)
    application.include_router(chat.router)

    # Mount Streamable HTTP MCP server directly on both /mcp and /mcp/ (no 307 redirect!)
    application.router.routes.append(
        Route("/mcp", endpoint=mcp_asgi, methods=["GET", "POST", "DELETE"])
    )
    application.router.routes.append(
        Route("/mcp/", endpoint=mcp_asgi, methods=["GET", "POST", "DELETE"])
    )

    return application


app = create_app()

"""FastAPI application entry point."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health
from app.api.routes import status as status_routes
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("Starting %s (env=%s)", settings.app_name, settings.app_env)
    yield
    logger.info("Shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="GraphRAG for Scientific Literature — PubMed abstracts + Neo4j + "
        "graph-enhanced retrieval + grounded LLM answers.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    app.include_router(health.router, prefix="/api/v1", tags=["health"])
    app.include_router(status_routes.router, prefix="/api/v1", tags=["status"])
    # Feature routers are registered in their increments (chunking/graph/retrieval/...).
    _register_feature_routers(app)
    return app


def _register_feature_routers(app: FastAPI) -> None:
    """Register optional routers if their modules are available (added in later increments)."""
    try:
        from app.api.routes import (
            chunking,
            evaluation,
            generation,
            graph,
            ingestion,
            retrieval,
        )

        app.include_router(ingestion.router, prefix="/api/v1", tags=["ingestion"])
        app.include_router(chunking.router, prefix="/api/v1", tags=["chunking"])
        app.include_router(graph.router, prefix="/api/v1", tags=["graph"])
        app.include_router(retrieval.router, prefix="/api/v1", tags=["retrieval"])
        app.include_router(generation.router, prefix="/api/v1", tags=["generation"])
        app.include_router(evaluation.router, prefix="/api/v1", tags=["evaluation"])
    except ImportError:  # pragma: no cover - routers not yet created
        pass


app = create_app()

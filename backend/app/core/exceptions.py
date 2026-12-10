"""Domain exceptions + FastAPI exception handlers producing consistent error envelopes."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.logging import sanitize


class GraphRAGError(Exception):
    """Base domain error."""

    http_status = status.HTTP_500_INTERNAL_SERVER_ERROR
    code = "INTERNAL_ERROR"

    def __init__(self, message: str, *, detail: object | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


class NotFoundError(GraphRAGError):
    http_status = status.HTTP_404_NOT_FOUND
    code = "NOT_FOUND"


class ValidationError(GraphRAGError):
    http_status = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "VALIDATION_ERROR"


class Neo4jUnavailableError(GraphRAGError):
    http_status = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "NEO4J_UNAVAILABLE"

    def __init__(self, message: str, *, detail: object | None = None, error_category: str | None = None) -> None:
        super().__init__(message, detail=detail)
        # Safe classification only (authentication/network/configuration/database/timeout/...).
        # Never the raw driver message or credentials.
        self.error_category = error_category


class LLMProviderError(GraphRAGError):
    http_status = status.HTTP_502_BAD_GATEWAY
    code = "LLM_PROVIDER_ERROR"


class DatasetError(GraphRAGError):
    http_status = status.HTTP_502_BAD_GATEWAY
    code = "DATASET_ERROR"


class EmbeddingError(GraphRAGError):
    http_status = status.HTTP_502_BAD_GATEWAY
    code = "EMBEDDING_ERROR"


class GraphExpansionError(GraphRAGError):
    """Raised internally when graph expansion fails; retrieval catches + reports it."""

    http_status = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "GRAPH_EXPANSION_ERROR"


def _safe_detail(detail: object | None) -> object | None:
    if detail is None:
        return None
    if isinstance(detail, str):
        return sanitize(detail)
    if isinstance(detail, list):
        return [_safe_detail(x) for x in detail]
    if isinstance(detail, dict):
        return {str(k): _safe_detail(v) for k, v in detail.items()}
    return detail


def error_payload(code: str, message: str, detail: object | None = None) -> dict[str, object]:
    return {"error": {"code": code, "message": sanitize(message), "detail": _safe_detail(detail)}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(GraphRAGError)
    async def _graphrag_error(_: Request, exc: GraphRAGError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status,
            content=error_payload(exc.code, exc.message, exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Do not echo rejected input values (which may contain credentials or sensitive text).
        safe_errors = [
            {k: v for k, v in err.items() if k in {"type", "loc", "msg", "url"}}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=error_payload("VALIDATION_ERROR", "Request validation failed", safe_errors),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_payload("INTERNAL_ERROR", "An unexpected error occurred", str(exc) if get_settings().app_debug else None),
        )

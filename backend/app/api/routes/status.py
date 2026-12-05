"""Readiness/status endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.services.embedding_service import embedding_service

router = APIRouter()


@router.get("/status")
async def status() -> dict[str, object]:
    settings = get_settings()
    neo4j_ok = _neo4j_reachable()
    return {
        "status": "ok",
        "app": settings.app_name,
        "embedding_model": settings.embedding_model,
        "embedding_dimension": settings.embedding_dimension,
        "embedding_model_loaded": embedding_service.is_loaded(),
        "neo4j": {"reachable": neo4j_ok, "uri": settings.neo4j_uri, "database": settings.neo4j_database},
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
        "chunking_strategy": settings.chunking_strategy,
        "semantic_similarity_threshold": settings.semantic_similarity_threshold,
    }


def _neo4j_reachable() -> bool:
    try:
        from app.repositories.neo4j_repository import Neo4jRepository

        repo = Neo4jRepository()
        ok = repo.verify_connectivity()
        repo.close()
        return ok
    except Exception:  # noqa: BLE001 - readiness probe must not raise
        return False

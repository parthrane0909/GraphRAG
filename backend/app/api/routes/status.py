"""Readiness/status endpoint. No secrets or sensitive configuration exposed."""

from __future__ import annotations

import asyncio

import httpx
from fastapi import APIRouter

from app.core.config import get_settings
from app.services.embedding_service import embedding_service

router = APIRouter()


@router.get("/status")
async def status() -> dict[str, object]:
    settings = get_settings()
    neo4j_ok = await asyncio.to_thread(_neo4j_reachable)

    provider = settings.llm_provider.lower()
    llm_reachable: bool
    if provider == "openai":
        model = settings.openai_model or settings.llm_model
        credentials_present = bool(settings.openai_api_key)
        # Avoid an unsolicited paid request; report configuration honestly, not fake liveness.
        llm_reachable = credentials_present
        llm_detail = "credentials configured; no live completion checked" if credentials_present else "OPENAI_API_KEY not configured"
        llm_status = "connected" if credentials_present else "offline"
    else:
        model = settings.local_llm_model or settings.llm_model
        local_reachable, model_available, llm_detail = await _local_llm_status(model)
        llm_reachable = local_reachable
        if not local_reachable:
            llm_status = "offline"
        elif model_available is False:
            llm_status = "degraded"
        else:
            llm_status = "connected"

    embedding_loaded = embedding_service.is_loaded()
    checks = {
        "api": {"reachable": True, "status": "connected"},
        "neo4j": {"reachable": neo4j_ok, "status": "connected" if neo4j_ok else "offline",
                  "uri": settings.neo4j_uri, "database": settings.neo4j_database},
        "embedding": {"reachable": True, "status": "connected" if embedding_loaded else "degraded",
                      "loaded": embedding_loaded, "model": settings.embedding_model,
                      "dimension": settings.embedding_dimension},
        "llm": {"reachable": llm_reachable, "status": llm_status, "provider": provider,
                "model": model, "detail": llm_detail},
    }
    degraded = not neo4j_ok or not embedding_loaded or not llm_reachable or llm_status == "degraded"
    return {
        # Backwards-compatible fields
        "status": "ok" if not degraded else "degraded",
        "app": settings.app_name,
        "embedding_model": settings.embedding_model,
        "embedding_dimension": settings.embedding_dimension,
        "embedding_model_loaded": embedding_loaded,
        "neo4j": checks["neo4j"],
        "llm_provider": provider,
        "llm_model": model,
        "chunking_strategy": settings.chunking_strategy,
        "semantic_similarity_threshold": settings.semantic_similarity_threshold,
        # Richer independently-checked services
        "overall_status": "connected" if not degraded else "degraded",
        "api": checks["api"],
        "embedding": checks["embedding"],
        "llm": checks["llm"],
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


async def _local_llm_status(model: str) -> tuple[bool, bool | None, str]:
    """Check Ollama /api/tags or OpenAI-compatible /models; timeout; no generated request."""
    s = get_settings()
    base = s.local_llm_base_url.rstrip("/")
    root = base.removesuffix("/v1")
    timeout = httpx.Timeout(2.5, connect=1.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        # Ollama inventory
        try:
            resp = await client.get(root + "/api/tags")
            if resp.status_code == 200:
                payload = resp.json()
                names = [str(m.get("name") or m.get("model") or "") for m in payload.get("models", [])]
                available = any(n == model or n.split(":")[0] == model.split(":")[0] for n in names)
                return True, available, "Ollama reachable" if available else "Ollama reachable; model not listed"
        except Exception:  # noqa: BLE001 - try OpenAI-compatible inventory
            pass
        # TGI / OpenAI-compatible inventory
        try:
            resp = await client.get(base + "/models")
            if resp.status_code == 200:
                payload = resp.json()
                data = payload.get("data", []) if isinstance(payload, dict) else []
                names = [str(m.get("id") or m.get("name") or "") for m in data]
                model_available = any(n == model or model in n for n in names) if names else None
                return True, model_available, "OpenAI-compatible server reachable"
            return False, None, f"Local LLM inventory returned HTTP {resp.status_code}"
        except Exception as exc:  # noqa: BLE001
            return False, None, f"Local LLM unavailable: {exc.__class__.__name__}"

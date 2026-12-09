"""Real service health checks; safe payloads only. No secrets returned."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings
from app.repositories.neo4j_repository import Neo4jRepository
from app.services.embedding_service import embedding_service


@dataclass
class HealthSnapshot:
    backend_api: dict[str, Any]
    neo4j: dict[str, Any]
    embedding: dict[str, Any]
    llm: dict[str, Any]
    overall_status: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "backend_api": self.backend_api,
            "neo4j": self.neo4j,
            "embedding": self.embedding,
            "llm": self.llm,
            "overall_status": self.overall_status,
        }


def _neo4j_reachable() -> bool:
    repo = Neo4jRepository()
    try:
        return repo.verify_connectivity()
    except Exception:  # noqa: BLE001 - health probe returns degraded/offline, never secrets
        return False
    finally:
        repo.close()


async def _local_llm_status(model: str) -> tuple[bool, bool | None, str]:
    """Reuse endpoint semantics without requiring FastAPI to be running."""
    s = get_settings()
    base = s.local_llm_base_url.rstrip("/")
    root = base.removesuffix("/v1")
    timeout = httpx.Timeout(2.5, connect=1.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            resp = await client.get(root + "/api/tags")
            if resp.status_code == 200:
                payload = resp.json()
                names = [str(m.get("name") or m.get("model") or "") for m in payload.get("models", [])]
                available = any(n == model or n.split(":")[0] == model.split(":")[0] for n in names)
                return True, available, "Ollama reachable" if available else "Ollama reachable; model not listed"
        except Exception:  # noqa: BLE001 - try OpenAI-compatible inventory
            pass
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


async def _llm_status() -> dict[str, Any]:
    s = get_settings()
    provider = s.llm_provider.lower()
    if provider == "openai":
        model = s.openai_model or s.llm_model
        credentials_present = bool(s.openai_api_key)
        return {
            "reachable": credentials_present,
            "status": "connected" if credentials_present else "offline",
            "provider": provider,
            "model": model,
            "detail": "credentials configured; no live completion checked"
            if credentials_present
            else "OPENAI_API_KEY not configured",
        }
    model = s.local_llm_model or s.llm_model
    reachable, model_available, detail = await _local_llm_status(model)
    status = "offline" if not reachable else "degraded" if model_available is False else "connected"
    return {"reachable": reachable, "status": status, "provider": provider, "model": model, "detail": detail}


async def _fastapi_status() -> dict[str, Any]:
    """Optional independently-running FastAPI check; not required for Streamlit retrieval."""
    base = os.environ.get("BACKEND_API_URL") or os.environ.get("VITE_API_TARGET")
    if not base:
        return {
            "reachable": None,
            "status": "not_required",
            "detail": "Streamlit uses direct Python services; no API target configured",
        }
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(base.rstrip("/") + "/api/v1/health")
        ok = resp.status_code == 200
        return {"reachable": ok, "status": "connected" if ok else "degraded", "detail": f"HTTP {resp.status_code}"}
    except Exception as exc:  # noqa: BLE001
        return {"reachable": False, "status": "offline", "detail": exc.__class__.__name__}


async def collect_health_async() -> HealthSnapshot:
    neo4j_ok = await asyncio.to_thread(_neo4j_reachable)
    llm = await _llm_status()
    backend_api = await _fastapi_status()
    embedding_loaded = embedding_service.is_loaded()
    s = get_settings()
    embedding = {
        "reachable": True,
        "status": "connected" if embedding_loaded else "degraded",
        "loaded": embedding_loaded,
        "model": s.embedding_model,
        "dimension": s.embedding_dimension,
        "batch_size": s.embedding_batch_size,
    }
    services = [neo4j_ok, embedding_loaded, llm["reachable"], llm["status"] != "degraded"]
    # Optional FastAPI None/not_required isn't a Streamlit requirement; false on it only degrades optional check.
    overall = "connected" if all(services) else "degraded"
    return HealthSnapshot(
        backend_api=backend_api,
        neo4j={"reachable": neo4j_ok, "status": "connected" if neo4j_ok else "offline"},
        embedding=embedding,
        llm=llm,
        overall_status=overall,
    )


def collect_health() -> dict[str, Any]:
    return asyncio.run(collect_health_async()).as_dict()

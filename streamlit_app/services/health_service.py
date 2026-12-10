"""Real service health checks; safe payloads only. No secrets returned."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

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


def _neo4j_status() -> dict[str, Any]:
    """Separate connectivity + database-selection status, with safe error classification.

    Reuses the app's cached read-only driver instead of creating one per health rerun.
    Never returns raw driver messages, URIs, usernames or credentials.
    """
    created_repo = False
    repo = None
    try:
        from streamlit_app.services.graph_service import get_repo

        repo = get_repo()
    except Exception:  # noqa: BLE001 - bare/unit context or cache unavailable: safe isolated fallback
        repo = Neo4jRepository()
        created_repo = True
    try:
        connection = repo.diagnose_connection()
        if connection.get("reachable"):
            database = repo.diagnose_database()
        else:
            database = {
                "reachable": None,
                "error_type": None,
                "error_category": None,
                "database": None,
                "message": "Database selection not checked because the Neo4j connection failed.",
            }
        return {
            "reachable": bool(connection.get("reachable")),
            "status": "connected" if connection.get("reachable") else "offline",
            "error_type": connection.get("error_type"),
            "error_category": connection.get("error_category"),
            "message": connection.get("message"),
            "database": {
                "reachable": database.get("reachable"),
                "status": (
                    "connected"
                    if database.get("reachable")
                    else "offline"
                    if database.get("reachable") is False
                    else "not_checked"
                ),
                "error_type": database.get("error_type"),
                "error_category": database.get("error_category"),
                "database": database.get("database"),
                "message": database.get("message"),
            },
        }
    except Exception as exc:  # noqa: BLE001 - health probe returns safe offline state
        from app.repositories.neo4j_repository import classify_neo4j_error

        classification = classify_neo4j_error(exc)
        return {
            "reachable": False,
            "status": "offline",
            "error_type": classification["error_type"],
            "error_category": classification["category"],
            "message": classification["message"],
            "database": {
                "reachable": None,
                "status": "not_checked",
                "error_type": None,
                "error_category": None,
                "database": None,
                "message": "Database selection not checked because the Neo4j connection failed.",
            },
        }
    finally:
        if created_repo:
            repo.close()


def _neo4j_reachable() -> bool:
    """Backward-compatible boolean; prefer `_neo4j_status` for diagnostics."""
    return bool(_neo4j_status().get("reachable"))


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


def _provider_label(provider: str, base_url: str) -> str:
    """Human label from actual endpoint; never call Groq Ollama."""
    host = (urlsplit(base_url).hostname or "").lower()
    if provider == "openai":
        if host.endswith("groq.com"):
            return "Groq"
        if host.endswith("openai.com"):
            return "OpenAI"
        return "OpenAI-compatible"
    if provider in {"local", "ollama", "tgi"}:
        if "ollama" in host or host in {"localhost", "127.0.0.1"} and ":11434" in base_url:
            return "Ollama"
        return "Local OpenAI-compatible"
    return provider or "LLM"


async def _llm_status() -> dict[str, Any]:
    s = get_settings()
    provider = s.llm_provider.lower()
    if provider == "openai":
        model = s.openai_model or s.llm_model
        credentials_present = bool(s.openai_api_key)
        return {
            "reachable": credentials_present,
            # A present key is configuration, not proof of authentication or model availability.
            "status": "configured" if credentials_present else "offline",
            "provider": provider,
            "provider_label": _provider_label(provider, s.openai_base_url),
            "model": model,
            "live_verified": False,
            "detail": "credentials configured; no live completion checked"
            if credentials_present
            else "OPENAI_API_KEY not configured",
        }
    model = s.local_llm_model or s.llm_model
    reachable, model_available, detail = await _local_llm_status(model)
    status = "offline" if not reachable else "degraded" if model_available is False else "connected"
    return {
        "reachable": reachable,
        "status": status,
        "provider": provider,
        "provider_label": _provider_label(provider, s.local_llm_base_url),
        "model": model,
        "live_verified": False,
        "detail": detail,
    }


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


def _embedding_status() -> dict[str, Any]:
    """Lazy `not_initialized` is configured, not degraded; only an actual failure is failed."""
    loaded = embedding_service.is_loaded()
    state = embedding_service.state()
    failed = state == "failed"
    s = get_settings()
    return {
        # Lazy, not initialized is not a failure. Only a real load/inference failure is unreachable.
        "reachable": not failed,
        "status": (
            "connected"
            if loaded
            else "initializing"
            if state == "initializing"
            else "failed"
            if failed
            else "configured"
        ),
        "state": state,
        "loaded": loaded,
        "model": s.embedding_model,
        "dimension": s.embedding_dimension,
        "batch_size": s.embedding_batch_size,
        "last_error_type": embedding_service.last_error_type(),
    }


async def collect_health_async() -> HealthSnapshot:
    neo4j = await asyncio.to_thread(_neo4j_status)
    llm = await _llm_status()
    backend_api = await _fastapi_status()
    embedding = _embedding_status()
    embedding_loaded = bool(embedding["loaded"])
    embedding_failed = embedding["state"] == "failed"
    database_ok = neo4j["database"]["reachable"] is not False
    services = [neo4j["reachable"], database_ok, not embedding_failed, llm["reachable"], llm["status"] != "degraded"]
    # Optional FastAPI None/not_required isn't a Streamlit requirement; false on it only degrades optional check.
    if all(services):
        overall = "connected" if embedding_loaded and llm["status"] == "connected" else "configured"
    else:
        overall = "degraded"
    return HealthSnapshot(
        backend_api=backend_api,
        neo4j=neo4j,
        embedding=embedding,
        llm=llm,
        overall_status=overall,
    )


def collect_health() -> dict[str, Any]:
    return asyncio.run(collect_health_async()).as_dict()

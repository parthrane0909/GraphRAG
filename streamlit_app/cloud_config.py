"""Deployment readiness + connection validation for local + remote Streamlit use."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

VALID_NEO4J_SCHEMES = {"bolt", "bolt+s", "bolt+ssc", "neo4j", "neo4j+s", "neo4j+ssc"}
VALID_LLM_PROVIDERS = {"local", "ollama", "tgi", "openai"}
LOCAL_HOSTNAMES = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "host.docker.internal"}
REQUIRED_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REQUIRED_EMBEDDING_DIMENSION = 384


@dataclass
class ConnectionCheck:
    ok: bool
    message: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error_type: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "reachable": self.ok,
            "status": "connected" if self.ok else "offline",
            "message": self.message,
            "errors": self.errors,
            "warnings": self.warnings,
            "error_type": self.error_type,
            **self.details,
        }


def settings_or_current(settings=None):
    if settings is not None:
        return settings
    from app.core.config import get_settings

    return get_settings()


def validate_neo4j_configuration(settings=None, *, require_remote: bool = False) -> list[str]:
    """Return safe, actionable messages; never include URI user info or password values."""
    s = settings_or_current(settings)
    errors: list[str] = []
    uri = str(getattr(s, "neo4j_uri", "") or "").strip()
    user = str(getattr(s, "neo4j_user", "") or "").strip()
    password = str(getattr(s, "neo4j_password", "") or "").strip()
    database = str(getattr(s, "neo4j_database", "") or "").strip()

    if not uri:
        errors.append("Set NEO4J_URI to a remotely accessible Neo4j URI, or bolt://localhost:7687 for local Docker.")
    else:
        try:
            parsed = urlsplit(uri)
            scheme = parsed.scheme.lower()
            if scheme not in VALID_NEO4J_SCHEMES:
                errors.append(
                    "NEO4J_URI scheme must be one of bolt, bolt+s, bolt+ssc, neo4j, neo4j+s, neo4j+ssc; "
                    "for Neo4j Aura/cloud, prefer neo4j+s://…."
                )
            if not parsed.hostname:
                errors.append("NEO4J_URI must include a database hostname.")
            if parsed.username or parsed.password:
                errors.append("Do not put credentials in NEO4J_URI; use NEO4J_USER + NEO4J_PASSWORD secrets.")
            if require_remote and _is_local_hostname(parsed.hostname):
                errors.append(
                    "NEO4J_URI points at localhost or a local-only host; Streamlit Community Cloud cannot reach it. "
                    "Use a remote Neo4j service with firewall/IP allowlist + TLS, commonly neo4j+s://…."
                )
        except ValueError:
            errors.append("NEO4J_URI is not a valid URI; check scheme, host, TLS suffix, port, and punctuation.")

    if not user:
        errors.append("Set NEO4J_USER secret (local default is usually neo4j; remote uses provider credentials).")
    if not password:
        errors.append("Set NEO4J_PASSWORD secret; never put it in source or NEO4J_URI.")
    if not database:
        errors.append("Set NEO4J_DATABASE secret (commonly neo4j); verify the database exists + user has access.")

    return errors


def check_neo4j_connection(settings=None, *, require_remote: bool = False) -> ConnectionCheck:
    """Validate + `verify_connectivity` only; no schema creation, reads of secrets in output, or mutation."""
    s = settings_or_current(settings)
    errors = validate_neo4j_configuration(s, require_remote=require_remote)
    warnings = _neo4j_warnings(s, require_remote=require_remote)
    if errors:
        return ConnectionCheck(
            ok=False,
            message="Neo4j is not configured. Correct the listed settings; no connection test was attempted.",
            errors=errors,
            warnings=warnings,
            error_type="CONFIGURATION",
        )

    from app.repositories.neo4j_repository import Neo4jRepository

    repo = Neo4jRepository()
    try:
        diagnosis = repo.diagnose_connection()
    finally:
        repo.close()

    if diagnosis.get("reachable"):
        return ConnectionCheck(
            ok=True,
            message="Neo4j connection verified. Check vector retrieval separately; schema + graph are not changed.",
            warnings=warnings,
            details={"database": str(getattr(s, "neo4j_database", "") or "")},
        )

    error_type = str(diagnosis.get("error_type") or "ConnectionError")
    return ConnectionCheck(
        ok=False,
        message=_neo4j_failure_message(error_type),
        errors=[_neo4j_failure_message(error_type)],
        warnings=warnings,
        error_type=error_type,
    )


def _neo4j_warnings(s, *, require_remote: bool) -> list[str]:
    warnings: list[str] = []
    uri = str(getattr(s, "neo4j_uri", "") or "")
    try:
        parsed = urlsplit(uri)
    except ValueError:
        return warnings
    if _is_local_hostname(parsed.hostname):
        warnings.append("Local Docker Neo4j is reachable only on this machine; use remote Neo4j + secrets for Community Cloud.")
    elif parsed.scheme in {"bolt", "neo4j"}:
        warnings.append(
            "Remote Neo4j without a +s/+ssc TLS suffix may fail; prefer provider-specified neo4j+s:// or bolt+s://."
        )
    if require_remote and parsed.scheme in {"bolt", "neo4j"}:
        warnings.append("Confirm firewall/IP allowlist + TLS settings in the remote Neo4j provider.")
    return warnings


def _neo4j_failure_message(error_type: str) -> str:
    name = error_type.lower()
    if "auth" in name or "unauthorized" in name or "permission" in name:
        return (
            "Neo4j authentication/authorization failed. Verify NEO4J_USER + NEO4J_PASSWORD secrets, "
            "database access, and provider-approved auth; no password is shown."
        )
    if "config" in name or "value" in name or "invalid" in name or "scheme" in name:
        return (
            "Neo4j URI/configuration failed. Check scheme (neo4j+s/bolt+s as provider requires), host, port, TLS, "
            "and secret punctuation; no connection output is printed."
        )
    if "database" in name or "notfound" in name:
        return "Neo4j database was not found. Check NEO4J_DATABASE + user permissions; do not recreate the graph."
    if "timedout" in name or "timeout" in name:
        return (
            "Neo4j connection timed out. Check service availability, remote host, TLS, firewall, provider IP allowlist, "
            "and any Community Cloud egress restrictions."
        )
    if "serviceunavailable" in name or "sessionexpired" in name or "connect" in name or name == "oserror":
        return (
            "Cannot reach Neo4j. Check remote URI + host + port, service status, TLS, firewall/IP allowlist; "
            "localhost only works for local Docker. No data was changed."
        )
    return (
        "Neo4j connectivity check failed. Verify URI, credentials, database, TLS, network allowlist, and provider logs; "
        "no secrets or raw driver output are shown. No data was changed."
    )


def validate_llm_configuration(settings=None, *, require_remote: bool = False) -> list[str]:
    """Validate provider configuration without calling paid models or printing keys."""
    s = settings_or_current(settings)
    provider = str(getattr(s, "llm_provider", "") or "").strip().lower()
    errors: list[str] = []

    if provider not in VALID_LLM_PROVIDERS:
        return [
            "LLM_PROVIDER must be `local` (Ollama/TGI; includes remote OpenAI-compatible local provider) "
            "or `openai` (existing OpenAI-compatible provider); no model was automatically switched."
        ]

    if provider == "openai":
        api_key = str(getattr(s, "openai_api_key", "") or "").strip()
        base_url = str(getattr(s, "openai_base_url", "") or "").strip()
        model = str(getattr(s, "openai_model", "") or getattr(s, "llm_model", "") or "").strip()
        if not api_key:
            errors.append("Set OPENAI_API_KEY in Streamlit secrets; it is required for LLM_PROVIDER=openai and is never shown.")
        if not base_url:
            errors.append("Set OPENAI_BASE_URL to the hosted OpenAI-compatible API base URL, commonly ending in /v1.")
        elif not _valid_http_url(base_url):
            errors.append("OPENAI_BASE_URL must be an http(s) API base URL, commonly ending in /v1; check punctuation + TLS.")
        elif require_remote and _is_local_url(base_url):
            errors.append("OPENAI_BASE_URL points at localhost/local-only hosting; Community Cloud needs a remotely accessible provider.")
        if not model:
            errors.append("Set OPENAI_MODEL (or LLM_MODEL) to a model enabled for your provider; no model is silently substituted.")
    else:  # existing LocalProvider → Ollama / TGI / remote OpenAI-compatible server
        base_url = str(getattr(s, "local_llm_base_url", "") or "").strip()
        model = str(getattr(s, "local_llm_model", "") or getattr(s, "llm_model", "") or "").strip()
        if not base_url:
            errors.append("Set LOCAL_LLM_BASE_URL to an Ollama/TGI OpenAI-compatible base URL, commonly ending in /v1.")
        elif not _valid_http_url(base_url):
            errors.append("LOCAL_LLM_BASE_URL must be an http(s) base URL, commonly ending in /v1; check punctuation + TLS.")
        elif require_remote and _is_local_url(base_url):
            errors.append(
                "LOCAL_LLM_BASE_URL points at localhost or local-only hosting; Community Cloud cannot reach your local Ollama. "
                "Use a secured remotely accessible Ollama/TGI or switch configuration-driven LLM_PROVIDER=openai."
            )
        if not model:
            errors.append("Set LOCAL_LLM_MODEL (or LLM_MODEL); verify model availability; no model is silently changed.")
        # LOCAL_LLM_API_KEY remains optional; remote gateways may require a secret key.
    return errors


def check_llm_configuration(settings=None, *, require_remote: bool = False) -> ConnectionCheck:
    errors = validate_llm_configuration(settings, require_remote=require_remote)
    s = settings_or_current(settings)
    provider = str(getattr(s, "llm_provider", "") or "").lower()
    warnings: list[str] = []
    if provider in {"local", "ollama", "tgi"}:
        warnings.append("Local Ollama/TGI requires a remotely accessible secured endpoint on Community Cloud; localhost works only locally.")
    if provider == "openai":
        warnings.append("No live completion is sent by this check; verify provider model name + billing + outbound access separately.")
    return ConnectionCheck(
        ok=not errors,
        message="LLM provider configuration is complete; no API key was displayed + no paid/live model call was made."
        if not errors
        else "LLM provider is not fully configured; correct listed fields. No model was automatically switched.",
        errors=errors,
        warnings=warnings,
        details={"provider": provider or "unavailable", "model_configured": bool(getattr(s, "llm_model", None))},
    )


def check_embedding_configuration(settings=None, *, initialize: bool = False) -> ConnectionCheck:
    """Verify fixed contract; optional `initialize=True` runs one real embedding + checks 384 dims."""
    s = settings_or_current(settings)
    errors: list[str] = []
    model = str(getattr(s, "embedding_model", "") or "")
    dimension = int(getattr(s, "embedding_dimension", 0) or 0)
    if model != REQUIRED_EMBEDDING_MODEL:
        errors.append(f"EMBEDDING_MODEL must remain `{REQUIRED_EMBEDDING_MODEL}`; no substitute model is selected.")
    if dimension != REQUIRED_EMBEDDING_DIMENSION:
        errors.append("EMBEDDING_DIMENSION must remain 384; vector index + graph embeddings require 384-dimensional vectors.")

    if errors:
        return ConnectionCheck(ok=False, message="Embedding contract is invalid.", errors=errors)

    if not initialize:
        return ConnectionCheck(
            ok=True,
            message=(
                "Embedding model name + 384-dimensional contract are configured. First query will download/cache "
                "all-MiniLM-L6-v2 if not cached; no model was downloaded by this check."
            ),
            details={"model": model, "dimension": dimension},
        )

    try:
        from app.services.embedding_service import embedding_service

        vector = embedding_service.embed_one("GraphRAG Science embedding readiness check")
        actual = len(vector)
        if actual != REQUIRED_EMBEDDING_DIMENSION:
            return ConnectionCheck(
                ok=False,
                message="Embedding initialization returned the wrong dimension; vector retrieval cannot run.",
                errors=[f"Expected 384-dimensional output, received {actual}; no vector index was changed."],
                details={"model": model, "dimension": actual},
            )
        return ConnectionCheck(
            ok=True,
            message="Real embedding initialization succeeded + output has 384 dimensions; no graph data changed.",
            details={"model": model, "dimension": actual},
        )
    except Exception as exc:  # noqa: BLE001 - no raw model output/secrets
        return ConnectionCheck(
            ok=False,
            message=(
                "Embedding model could not initialize. Check internet download access, HF_TOKEN only if needed, "
                "writable model cache, RAM + CPU resources, and first-run timeout; no model was substituted."
            ),
            errors=[f"Embedding initialization failed: {exc.__class__.__name__}"],
            error_type=exc.__class__.__name__,
            details={"model": model, "dimension": dimension},
        )


def generated_artifacts_status() -> list[dict[str, Any]]:
    """Report actual generated-artifact presence; never synthesize dataset or evaluation content."""
    from streamlit_app.config import chunk_output_dir, evaluation_output_dir, processed_dir

    checks: list[tuple[str, Path]] = [
        ("dataset audit", processed_dir() / "dataset_audit.json"),
        ("dataset configuration", processed_dir() / "dataset_config.json"),
        ("matching PubMedQA", processed_dir() / "matching_pubmedqa.jsonl"),
        ("fixed-token chunks", chunk_output_dir() / "fixed_token.jsonl"),
        ("sentence chunks", chunk_output_dir() / "sentence.jsonl"),
        ("semantic chunks", chunk_output_dir() / "semantic.jsonl"),
        ("saved evaluation", evaluation_output_dir() / "evaluation_report.json"),
    ]
    return [{"artifact": name, "exists": path.exists(), "location": str(path)} for name, path in checks]


def neo4j_connection_guidance(settings=None) -> list[str]:
    """Render safe local + remote troubleshooting; no secrets in message."""
    s = settings_or_current(settings)
    provider = str(getattr(s, "llm_provider", "") or "").lower()
    _ = provider
    return [
        "Local Docker: `docker compose up -d neo4j`, keep NEO4J_URI=bolt://localhost:7687, matching NEO4J_PASSWORD, "
        "and an existing populated Neo4j 5.26 + APOC + GDS database; do not run reset or re-ingestion.",
        "Streamlit Community Cloud: localhost/127.0.0.1/host.docker.internal + local Docker volumes are not reachable. "
        "Provide a remotely accessible Neo4j service (for example Neo4j Aura-compatible `neo4j+s://…`, or a secured "
        "self-hosted `neo4j+s`/`bolt+s` endpoint) + remote URI/database/user/password in Streamlit secrets.",
        "Check provider-mandated TLS scheme, host, port, firewall, IP allowlist, database name + user permissions. "
        "Confirm `chunk_embedding_index`, `Chunk.embedding`, `MENTIONS`, `HAS_CHUNK`, `SEMANTIC_SIMILAR`, `Article`, `Entity`, "
        "`Chunk`, and populated real embeddings already exist; this app never creates/recreates/migrates them.",
    ]


def llm_connection_guidance(settings=None) -> list[str]:
    s = settings_or_current(settings)
    provider = str(getattr(s, "llm_provider", "") or "").lower()
    if provider == "openai":
        return [
            "Community Cloud remote LLM: `LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` secrets. "
            "Use any provider already supported through the existing OpenAI-compatible API; base URL commonly ends in `/v1`. "
            "Use provider-specific key name `OPENAI_API_KEY`; verify provider docs for base URL + model + egress + billing. "
            "Keys are secrets only; no key is logged/shown. No model/provider was silently changed.",
            "Local development can keep `LLM_PROVIDER=local` + Ollama/TGI, or `LLM_PROVIDER=openai` + local-compatible "
            "`OPENAI_BASE_URL`, explicitly configured; no automatic fallback.",
        ]
    return [
        "Existing local provider `LLM_PROVIDER=local` targets Ollama/TGI OpenAI-compatible `/v1`. Local Docker + Ollama "
        "works locally, but Community Cloud cannot reach `localhost`.",
        "Community Cloud remote option A: secured remotely accessible Ollama/TGI + `LOCAL_LLM_BASE_URL`, `LOCAL_LLM_MODEL`, "
        "optional `LOCAL_LLM_API_KEY`, provider auth + firewall + TLS.",
        "Community Cloud remote option B: `LLM_PROVIDER=openai` + `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` "
        "for a hosted OpenAI-compatible provider. No extra provider rewrite; no silent model switch.",
    ]


def _valid_http_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname)
    except ValueError:
        return False


def _is_local_url(url: str) -> bool:
    try:
        return _is_local_hostname(urlsplit(url).hostname)
    except ValueError:
        return False


def _is_local_hostname(hostname: str | None) -> bool:
    if not hostname:
        return False
    h = hostname.strip().lower().strip("[]")
    return h in LOCAL_HOSTNAMES or h.endswith((".local", ".internal"))

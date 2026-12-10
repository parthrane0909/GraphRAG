"""Deployment readiness + connection validation for local + remote Streamlit use."""

from __future__ import annotations

import math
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
    component: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "component": self.component,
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


def check_neo4j_connection(settings=None, *, require_remote: bool = False, repo=None) -> ConnectionCheck:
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
            component="Neo4j connectivity",
        )

    from app.repositories.neo4j_repository import Neo4jRepository

    created_repo = repo is None
    active_repo = repo or Neo4jRepository()
    try:
        diagnosis = active_repo.diagnose_connection()
    finally:
        if created_repo:
            active_repo.close()

    if diagnosis.get("reachable"):
        return ConnectionCheck(
            ok=True,
            message="Neo4j connection verified. Check vector retrieval separately; schema + graph are not changed.",
            warnings=warnings,
            details={"database": str(getattr(s, "neo4j_database", "") or "")},
            component="Neo4j connectivity",
        )

    error_type = str(diagnosis.get("error_type") or "ConnectionError")
    error_category = str(diagnosis.get("error_category") or "unknown")
    return ConnectionCheck(
        ok=False,
        message=_neo4j_failure_message(error_type),
        errors=[_neo4j_failure_message(error_type)],
        warnings=warnings,
        error_type=error_type,
        details={"error_category": error_category},
        component="Neo4j connectivity",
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
        finite = all(math.isfinite(float(value)) for value in vector)
        norm = math.sqrt(sum(float(value) * float(value) for value in vector))
        state = embedding_service.state()
        if actual != REQUIRED_EMBEDDING_DIMENSION:
            return ConnectionCheck(
                ok=False,
                message="Embedding initialization returned the wrong dimension; vector retrieval cannot run.",
                errors=[f"Expected 384-dimensional output, received {actual}; no vector index was changed."],
                details={"model": model, "dimension": actual, "finite": finite, "state": state},
            )
        if not finite:
            return ConnectionCheck(
                ok=False,
                message="Embedding initialization returned non-finite values; vector retrieval cannot be trusted.",
                errors=["Expected finite embedding values; no model or graph embeddings were changed."],
                details={"model": model, "dimension": actual, "finite": finite, "state": state},
            )
        return ConnectionCheck(
            ok=True,
            message="Real embedding initialization succeeded: 384 finite dimensions; no graph data changed.",
            details={"model": model, "dimension": actual, "finite": finite, "l2_norm": round(norm, 6), "state": state},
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


def is_local_service_url(url: str) -> bool:
    """True for localhost/local-only hosts; used by readiness and secrets diagnostics."""
    return _is_local_url(url)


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


def check_neo4j_database(settings=None, *, repo=None) -> ConnectionCheck:
    """Separate read-only database-selection check (`RETURN 1`); no schema or data changes."""
    from app.repositories.neo4j_repository import Neo4jRepository

    created_repo = repo is None
    active_repo = repo or Neo4jRepository()
    try:
        diagnosis = active_repo.diagnose_database()
    finally:
        if created_repo:
            active_repo.close()

    database = str(diagnosis.get("database") or "")
    if diagnosis.get("reachable"):
        return ConnectionCheck(
            ok=True,
            component="Neo4j database selection",
            message=f"Configured database `{database}` accepted a read-only RETURN 1 query.",
            details={"database": database},
        )
    category = str(diagnosis.get("error_category") or "unknown")
    error_type = str(diagnosis.get("error_type") or "DatabaseError")
    return ConnectionCheck(
        ok=False,
        component="Neo4j database selection",
        message=(
            "Neo4j database selection failed. Check NEO4J_DATABASE and the user's access; "
            "connectivity alone does not prove the database exists."
        ),
        errors=[f"Safe classification: {category} ({error_type}). No graph data was changed."],
        error_type=error_type,
        details={"database": database or "unavailable", "error_category": category},
    )


def check_neo4j_vector_index(settings=None, *, repo=None) -> ConnectionCheck:
    """Read-only validation of the existing 384-dimensional cosine vector index."""
    s = settings_or_current(settings)
    name = str(getattr(s, "vector_index_name", "") or "chunk_embedding_index")
    dimension = int(getattr(s, "embedding_dimension", 384) or 384)

    from app.repositories.neo4j_repository import Neo4jRepository

    created_repo = repo is None
    active_repo = repo or Neo4jRepository()
    try:
        rows = active_repo.run(
            """
            SHOW INDEXES YIELD name, type, entityType, labelsOrTypes, properties, state, options
            WHERE name = $name
            RETURN name, type, entityType, labelsOrTypes, properties, state, options
            """,
            {"name": name},
        )
    except Exception as exc:  # noqa: BLE001 - classify safely, never surface raw driver details
        return ConnectionCheck(
            ok=False,
            component="Neo4j vector index",
            message="Vector index could not be inspected. Verify Neo4j connectivity first; no index was created or changed.",
            errors=[f"Index inspection failed: {exc.__class__.__name__}"],
            error_type=exc.__class__.__name__,
        )
    finally:
        if created_repo:
            active_repo.close()

    if not rows:
        return ConnectionCheck(
            ok=False,
            component="Neo4j vector index",
            message=f"Vector index `{name}` is missing.",
            errors=[
                "Do not recreate the graph or re-ingest. Verify the migrated database contains the existing vector index; "
                "only create it with explicit approval + a verified migration plan."
            ],
        )

    row = rows[0]
    options = row.get("options") or {}
    if not isinstance(options, dict):
        options = {}
    index_config = options.get("indexConfig") or {}
    if not isinstance(index_config, dict):
        index_config = {}
    actual_dimension = index_config.get("vector.dimensions")
    similarity = str(index_config.get("vector.similarity_function") or "").lower()
    labels = row.get("labelsOrTypes") or []
    properties = row.get("properties") or []
    errors: list[str] = []
    if str(row.get("type")) != "VECTOR":
        errors.append(f"Expected a VECTOR index, found `{row.get('type')}`.")
    if str(row.get("state")) != "ONLINE":
        errors.append(f"Index state is `{row.get('state')}`, expected ONLINE.")
    if "Chunk" not in labels:
        errors.append("Vector index must target the `Chunk` label.")
    if "embedding" not in properties:
        errors.append("Vector index must target `Chunk.embedding`.")
    try:
        actual_dimension_int = int(actual_dimension) if actual_dimension is not None else None
    except (TypeError, ValueError):
        actual_dimension_int = None
    if actual_dimension_int != dimension:
        errors.append(f"Expected {dimension} vector dimensions, found `{actual_dimension}`.")
    if similarity != "cosine":
        errors.append(f"Expected cosine similarity, found `{similarity or 'unavailable'}`.")

    details = {
        "index_name": name,
        "index_type": row.get("type"),
        "index_state": row.get("state"),
        "labels": labels,
        "properties": properties,
        "dimension": actual_dimension_int,
        "similarity_function": similarity or None,
    }
    if errors:
        return ConnectionCheck(
            ok=False,
            component="Neo4j vector index",
            message="Vector index exists but does not match the required GraphRAG contract.",
            errors=errors,
            details=details,
        )
    return ConnectionCheck(
        ok=True,
        component="Neo4j vector index",
        message=f"Vector index `{name}` is ONLINE, {dimension}-dimensional, cosine, on Chunk.embedding.",
        details=details,
    )


def check_gds_availability(settings=None, *, repo=None) -> ConnectionCheck:
    """Read-only check for GDS procedures used by optional PageRank/Betweenness reranking."""
    from app.repositories.neo4j_repository import Neo4jRepository

    required = ["gds.betweenness.stream", "gds.graph.drop", "gds.graph.project.cypher", "gds.pageRank.stream", "gds.util.asNode"]
    created_repo = repo is None
    active_repo = repo or Neo4jRepository()
    try:
        rows = active_repo.run(
            "CALL gds.list() YIELD name WHERE name IN $required RETURN collect(name) AS available",
            {"required": required},
        )
        version_rows = active_repo.run("RETURN gds.version() AS version")
    except Exception as exc:  # noqa: BLE001 - procedure absence is an expected cloud condition
        return ConnectionCheck(
            ok=False,
            component="GDS availability",
            message="Neo4j Graph Data Science is not available on this database connection.",
            errors=[
                "Centrality reranking (PageRank/Betweenness) cannot run unchanged. Retrieval, graph expansion, fusion, "
                "query decomposition, evidence and citations remain available. Use Aura Graph Analytics / an AuraDB GDS "
                "plugin-enabled tier, or a Neo4j deployment with GDS; do not silently remove centrality."
            ],
            error_type=exc.__class__.__name__,
        )
    finally:
        if created_repo:
            active_repo.close()

    available = set((rows[0] if rows else {}).get("available") or [])
    missing = [name for name in required if name not in available]
    version = str((version_rows[0] if version_rows else {}).get("version") or "unavailable")
    if missing:
        return ConnectionCheck(
            ok=False,
            component="GDS availability",
            message="GDS is present but required centrality procedures are missing.",
            errors=[f"Missing: {', '.join(missing)}. Keep centrality optional + reported; do not fabricate centrality scores."],
            details={"gds_version": version, "available": sorted(available), "missing": missing},
        )
    return ConnectionCheck(
        ok=True,
        component="GDS availability",
        message=f"GDS {version} exposes the PageRank, Betweenness and projection procedures used by reranking.",
        details={"gds_version": version, "available": sorted(available)},
    )


def check_llm_authentication(settings=None, *, require_remote: bool = False) -> ConnectionCheck:
    """Configuration-level auth check only; no paid model call and no key output."""
    s = settings_or_current(settings)
    provider = str(getattr(s, "llm_provider", "") or "").strip().lower()
    if provider not in VALID_LLM_PROVIDERS:
        return ConnectionCheck(
            ok=False,
            component="LLM authentication",
            message="Unsupported LLM provider.",
            errors=["LLM_PROVIDER must be local, ollama, tgi or openai; no provider was switched."],
        )
    if provider == "openai":
        key = str(getattr(s, "openai_api_key", "") or "").strip()
        base = str(getattr(s, "openai_base_url", "") or "").strip()
        if not key:
            return ConnectionCheck(
                ok=False,
                component="LLM authentication",
                message="Hosted LLM API key is missing.",
                errors=["Set OPENAI_API_KEY in Streamlit secrets for LLM_PROVIDER=openai; keys are never displayed."],
            )
        if not _valid_http_url(base) or (require_remote and _is_local_url(base)):
            return ConnectionCheck(
                ok=False,
                component="LLM authentication",
                message="Hosted LLM endpoint is not a valid remote http(s) URL.",
                errors=["Set OPENAI_BASE_URL to the provider API base, commonly ending in /v1; no key is shown."],
            )
        return ConnectionCheck(
            ok=True,
            component="LLM authentication",
            message="API key is configured and hosted endpoint is valid. Authentication is not proven until a live request.",
            warnings=["Use the live 1-token check to verify authentication, model availability and rate limits."],
        )
    base_url = str(getattr(s, "local_llm_base_url", "") or "").strip()
    if not _valid_http_url(base_url) or (require_remote and _is_local_url(base_url)):
        return ConnectionCheck(
            ok=False,
            component="LLM authentication",
            message="Local-provider endpoint is not reachable remotely.",
            errors=["Set LOCAL_LLM_BASE_URL to a remote secured Ollama/TGI /v1 endpoint, or use LLM_PROVIDER=openai."],
        )
    return ConnectionCheck(
        ok=True,
        component="LLM authentication",
        message="Local-provider endpoint is configured. Any gateway key comes from LOCAL_LLM_API_KEY and is never shown.",
        warnings=["Community Cloud cannot reach localhost Ollama; use a remote endpoint or hosted OpenAI-compatible provider."]
        if require_remote
        else [],
    )


def check_llm_model(settings=None) -> ConnectionCheck:
    """Configured model identifier only; availability is verified only by an explicit live request."""
    s = settings_or_current(settings)
    provider = str(getattr(s, "llm_provider", "") or "").strip().lower()
    if provider == "openai":
        model = str(getattr(s, "openai_model", "") or getattr(s, "llm_model", "") or "").strip()
        source = "OPENAI_MODEL (or LLM_MODEL)"
    else:
        model = str(getattr(s, "local_llm_model", "") or getattr(s, "llm_model", "") or "").strip()
        source = "LOCAL_LLM_MODEL (or LLM_MODEL)"
    if not model:
        return ConnectionCheck(
            ok=False,
            component="LLM model availability",
            message="No LLM model identifier is configured.",
            errors=[f"Set {source}; no model is silently substituted."],
        )
    return ConnectionCheck(
        ok=True,
        component="LLM model availability",
        message=f"Model `{model}` is configured for provider `{provider}`; availability is not yet verified.",
        warnings=["Run the explicit live check; verify the model exists in your provider account + is enabled for your key."],
        details={"model": model, "provider": provider},
    )


def check_llm_live(settings=None) -> ConnectionCheck:
    """Explicit minimal real completion (max 1 token). May incur a tiny provider charge."""
    import asyncio

    from app.providers.llm.base import LLMMessage

    s = settings_or_current(settings)
    config_errors = validate_llm_configuration(s)
    if config_errors:
        return ConnectionCheck(
            ok=False,
            component="LLM live check",
            message="LLM is not fully configured; no live request was sent.",
            errors=config_errors,
        )
    timeout = float(getattr(s, "llm_timeout_seconds", 120.0) or 120.0)

    async def _call():
        from app.services.llm_service import get_llm_provider

        provider = get_llm_provider()
        return await asyncio.wait_for(
            provider.generate(
                [LLMMessage(role="user", content="Reply with the single word OK.")],
                model=None,
                temperature=0.0,
                max_tokens=1,
            ),
            timeout=timeout,
        )

    try:
        response = asyncio.run(_call())
    except TimeoutError:
        return ConnectionCheck(
            ok=False,
            component="LLM live check",
            message=f"LLM request timed out after {timeout:g}s.",
            errors=["Check provider availability, network, and model; no answer was fabricated."],
            error_type="TimeoutError",
        )
    except Exception as exc:  # noqa: BLE001 - classify by exception chain, no raw details
        root = exc
        seen: set[int] = set()
        while getattr(root, "__cause__", None) is not None and id(root) not in seen:
            seen.add(id(root))
            root = root.__cause__  # type: ignore[assignment]
        name = root.__class__.__name__.lower()
        if "ratelimit" in name or "429" in name:
            message = "LLM provider rate limit reached; retry later or check provider limits."
        elif "authentication" in name or "permission" in name or "unauthorized" in name:
            message = "LLM authentication/authorization failed; verify the API key secret and provider access."
        elif "notfound" in name or "badrequest" in name or "invalid" in name:
            message = "LLM model or request was rejected; verify the model identifier exists and is enabled."
        elif "timeout" in name:
            message = "LLM request timed out; check provider latency and timeout configuration."
        elif "connection" in name or "connect" in name:
            message = "LLM provider is unreachable; check base URL, TLS, egress and service status."
        else:
            message = "LLM provider request failed; check provider logs, model, key and network. No key is shown."
        return ConnectionCheck(
            ok=False,
            component="LLM live check",
            message=message,
            errors=[f"Provider error class: {root.__class__.__name__}"],
            error_type=root.__class__.__name__,
        )

    text = str(getattr(response, "text", "") or "").strip()
    if not text:
        return ConnectionCheck(
            ok=False,
            component="LLM live check",
            message="LLM returned an empty response.",
            errors=["Provider responded without text; no answer was fabricated. Check model/provider logs."],
            error_type="EmptyResponse",
        )
    return ConnectionCheck(
        ok=True,
        component="LLM live check",
        message="LLM authentication, model availability and a minimal completion succeeded.",
        details={
            "provider": getattr(response, "provider", None),
            "model": getattr(response, "model", None),
            "completion_tokens": getattr(response, "completion_tokens", None),
            "finish_reason": getattr(response, "finish_reason", None),
        },
    )


def check_embedding_service(settings=None) -> ConnectionCheck:
    """Independent embedding contract + initialization state; never initializes implicitly."""
    contract = check_embedding_configuration(settings)
    loaded = False
    actual_dimension = None
    model_name = None
    try:
        from app.services.embedding_service import embedding_service

        loaded = embedding_service.is_loaded()
        actual_dimension = embedding_service.dimension
        model_name = embedding_service.model_name
    except Exception as exc:  # noqa: BLE001 - report service state without model output
        return ConnectionCheck(
            ok=False,
            component="Embedding service",
            message="Embedding service could not be inspected.",
            errors=[f"Embedding service unavailable: {exc.__class__.__name__}"],
            error_type=exc.__class__.__name__,
        )
    details = {
        "loaded": loaded,
        "state": embedding_service.state(),
        "last_error_type": embedding_service.last_error_type(),
        "model": model_name,
        "dimension": actual_dimension,
    }
    if not contract.ok:
        return ConnectionCheck(
            ok=False,
            component="Embedding service",
            message="Embedding contract is invalid.",
            errors=contract.errors,
            details=details,
        )
    if actual_dimension != REQUIRED_EMBEDDING_DIMENSION:
        return ConnectionCheck(
            ok=False,
            component="Embedding service",
            message="Embedding service dimension does not match the stored 384-dimensional vectors.",
            errors=[f"Configured dimension: {actual_dimension}; expected 384. Do not change the model or graph embeddings silently."],
            details=details,
        )
    state = embedding_service.state()
    if state == "failed":
        return ConnectionCheck(
            ok=False,
            component="Embedding service",
            message="Embedding model failed to initialize or run; scientific retrieval cannot produce a query vector.",
            errors=[f"Last safe error type: {embedding_service.last_error_type() or 'unknown'}. Check cache/writable path, memory, network and model logs."],
            details=details,
        )
    if state == "initializing":
        return ConnectionCheck(
            ok=True,
            component="Embedding service",
            message=f"`{model_name}` is initializing in this process; wait for it to finish.",
            details=details,
        )
    return ConnectionCheck(
        ok=True,
        component="Embedding service",
        message=(
            f"`{model_name}` is initialized ({actual_dimension}-d). No model was downloaded or changed."
            if loaded
            else f"`{model_name}` is configured ({actual_dimension}-d) but not initialized. First query may download/cache it."
        ),
        details=details,
    )


def check_generated_artifacts() -> ConnectionCheck:
    rows = generated_artifacts_status()
    present = [row["artifact"] for row in rows if row["exists"]]
    missing = [row["artifact"] for row in rows if not row["exists"]]
    if not missing:
        return ConnectionCheck(
            ok=True,
            component="Generated artifacts",
            message=f"All {len(rows)} checked generated artifacts are present.",
            details={"present": present, "missing": []},
        )
    return ConnectionCheck(
        ok=False,
        component="Generated artifacts",
        message=f"{len(present)}/{len(rows)} checked generated artifacts are present in this environment.",
        warnings=[
            "Missing artifacts render as unavailable; they are never fabricated. Package reviewed safe artifacts or set "
            "DATA_DIR / CHUNK_OUTPUT_DIR / EVAL_OUTPUT_DIR to readable persistent storage. Core graph retrieval does not require them."
        ],
        details={"present": present, "missing": missing},
    )


def deployment_readiness(
    settings=None,
    *,
    require_remote: bool = False,
    repo=None,
    include_live_llm: bool = False,
) -> list[ConnectionCheck]:
    """Return independent component statuses. UI loading alone is never treated as healthy."""
    s = settings_or_current(settings)
    from app.repositories.neo4j_repository import Neo4jRepository

    created_repo = repo is None
    active_repo = repo or Neo4jRepository()
    try:
        connectivity = check_neo4j_connection(s, require_remote=require_remote, repo=active_repo)
        if connectivity.ok:
            database = check_neo4j_database(s, repo=active_repo)
            vector = check_neo4j_vector_index(s, repo=active_repo)
            gds = check_gds_availability(s, repo=active_repo)
        else:
            database = ConnectionCheck(
                ok=False,
                component="Neo4j database selection",
                message="Neo4j is unavailable; database selection was not checked.",
                errors=["Fix Neo4j connectivity first. No query was sent to the graph."],
            )
            vector = ConnectionCheck(
                ok=False,
                component="Neo4j vector index",
                message="Neo4j is unavailable; vector index was not checked.",
                errors=["Fix Neo4j connectivity first. No index was created or changed."],
            )
            gds = ConnectionCheck(
                ok=False,
                component="GDS availability",
                message="Neo4j is unavailable; GDS was not checked.",
                errors=["Fix Neo4j connectivity first. No projection was created."],
            )
    finally:
        if created_repo:
            active_repo.close()

    checks = [
        connectivity,
        database,
        vector,
        gds,
        check_llm_authentication(s, require_remote=require_remote),
        check_llm_model(s),
        check_embedding_service(s),
        check_generated_artifacts(),
    ]
    if include_live_llm:
        checks.append(check_llm_live(s))
    return checks

"""Streamlit secrets → existing backend settings; local environment always wins.

Only allow-listed configuration keys are imported. Secret values are never returned,
printed, logged, or included in diagnostics. Missing secrets are safe for local use.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

_SECRETS_PARSE_ERROR: str | None = None
_SECRETS_DIAGNOSTIC: dict[str, Any] = {
    "state": "not_loaded",
    "error_type": None,
    "loaded_keys": [],
    "localhost_configuration": False,
    "localhost_keys": [],
}

# Flat Streamlit secrets supported by backend.app.core.config.Settings.
FLAT_SECRET_KEYS = {
    # Application
    "APP_DEBUG",
    "APP_ENV",
    "APP_NAME",
    "LOG_LEVEL",
    # Neo4j
    "NEO4J_URI",
    "NEO4J_USER",
    "NEO4J_PASSWORD",
    "NEO4J_DATABASE",
    "NEO4J_BATCH_SIZE",
    "NEO4J_MAX_RETRY",
    # Embeddings + cache + vector contract
    "EMBEDDING_MODEL",
    "EMBEDDING_DIMENSION",
    "EMBEDDING_BATCH_SIZE",
    "VECTOR_INDEX_NAME",
    "HF_TOKEN",
    "HF_HOME",
    "HF_HUB_CACHE",
    "HF_HUB_OFFLINE",
    "HF_HUB_DOWNLOAD_TIMEOUT",
    "SENTENCE_TRANSFORMERS_HOME",
    "TRANSFORMERS_CACHE",
    "TRANSFORMERS_OFFLINE",
    "TORCH_HOME",
    # LLM provider + generation
    "LLM_PROVIDER",
    "LLM_MODEL",
    "LLM_DECOMPOSITION_MODEL",
    "LLM_TEMPERATURE",
    "LLM_MAX_TOKENS",
    "LLM_TIMEOUT_SECONDS",
    # Existing OpenAI-compatible provider
    "OPENAI_API_KEY",
    "OPENAI_MODEL",
    "OPENAI_BASE_URL",
    # Existing local Ollama / TGI provider (also usable for a remotely hosted Ollama/TGI service)
    "LOCAL_LLM_BASE_URL",
    "LOCAL_LLM_MODEL",
    "LOCAL_LLM_API_KEY",
    # Existing generated-artifact locations
    "DATA_DIR",
    "CHUNK_OUTPUT_DIR",
    "EVAL_OUTPUT_DIR",
    # Existing scientific + operational settings; loading a secret does not itself change scientific values.
    "RANDOM_SEED",
    "DATASET_SAMPLE_SIZE",
    "EVAL_SAMPLE_SIZE",
    "SEMANTIC_SIMILARITY_THRESHOLD",
    "RETRIEVAL_TOP_K",
    "GRAPH_EXPANSION_DEPTH",
    "FUSION_ALPHA",
    "FUSION_BETA",
    "CENTRALITY_LAMBDA",
    "CENTRALITY_ALGORITHM",
    "GRAPH_EXPAND",
    "FIXED_CHUNK_TOKENS",
    "FIXED_CHUNK_OVERLAP",
    "SENTENCE_CHUNK_TOKEN_LIMIT",
    "SEMANTIC_MIN_CLUSTER_SIZE",
    "SEMANTIC_MIN_SAMPLES",
    "SEMANTIC_CLUSTER_SELECTION_EPSILON",
    "SEMANTIC_CLUSTERER",
    "SEMANTIC_NOVELTY_HANDLING",
    "SEMANTIC_N_CLUSTERS",
    "CHUNKING_STRATEGY",
    "SCIENTIFIC_PAPERS_DATASET",
    "SCIENTIFIC_PAPERS_SUBSET",
    "PUBMEDQA_DATASET",
    "PUBMEDQA_SUBSET",
}

NESTED_SECRET_KEYS: dict[str, dict[str, str]] = {
    "neo4j": {
        "uri": "NEO4J_URI",
        "url": "NEO4J_URI",
        "user": "NEO4J_USER",
        "username": "NEO4J_USER",
        "password": "NEO4J_PASSWORD",
        "database": "NEO4J_DATABASE",
    },
    "database": {
        "uri": "NEO4J_URI",
        "user": "NEO4J_USER",
        "password": "NEO4J_PASSWORD",
        "database": "NEO4J_DATABASE",
    },
    "llm": {
        "provider": "LLM_PROVIDER",
        "model": "LLM_MODEL",
        "decomposition_model": "LLM_DECOMPOSITION_MODEL",
        "max_tokens": "LLM_MAX_TOKENS",
        "temperature": "LLM_TEMPERATURE",
        "timeout_seconds": "LLM_TIMEOUT_SECONDS",
        "api_key": "OPENAI_API_KEY",
        "base_url": "OPENAI_BASE_URL",
    },
    "openai": {
        "api_key": "OPENAI_API_KEY",
        "model": "OPENAI_MODEL",
        "base_url": "OPENAI_BASE_URL",
    },
    "local_llm": {
        "base_url": "LOCAL_LLM_BASE_URL",
        "model": "LOCAL_LLM_MODEL",
        "api_key": "LOCAL_LLM_API_KEY",
    },
    "ollama": {
        "base_url": "LOCAL_LLM_BASE_URL",
        "model": "LOCAL_LLM_MODEL",
        "api_key": "LOCAL_LLM_API_KEY",
    },
    "embedding": {
        "model": "EMBEDDING_MODEL",
        "dimension": "EMBEDDING_DIMENSION",
        "cache_folder": "SENTENCE_TRANSFORMERS_HOME",
    },
    "artifacts": {
        "data_dir": "DATA_DIR",
        "chunk_output_dir": "CHUNK_OUTPUT_DIR",
        "eval_output_dir": "EVAL_OUTPUT_DIR",
    },
}


def load_streamlit_secrets() -> list[str]:
    """Copy allow-listed `st.secrets` into environment only when local env is unset.

    Returns **names** of keys loaded, never secret values. Existing shell env vars,
    backend `.env`, and local development remain supported. Streamlit secrets win
    over `.env` only when no process environment value is set; explicit environment
    variables take precedence.
    """
    global _SECRETS_PARSE_ERROR, _SECRETS_DIAGNOSTIC
    _SECRETS_PARSE_ERROR = None
    secrets = _secrets_mapping()
    loaded_names: list[str] = []

    for key, value in secrets.items():
        name = str(key)
        if name in FLAT_SECRET_KEYS and _usable(value):
            if _set_if_unset(name, value):
                loaded_names.append(name)
            continue
        nested = NESTED_SECRET_KEYS.get(name.lower())
        if nested and isinstance(value, Mapping):
            for nested_key, env_name in nested.items():
                nested_value = value.get(nested_key)
                if env_name in FLAT_SECRET_KEYS and _usable(nested_value) and _set_if_unset(env_name, nested_value):
                    loaded_names.append(env_name)

    # `get_settings` is cached; app startup normally calls this first, but make
    # repeated tests / reloads safe without retaining stale connection settings.
    try:
        from app.core.config import get_settings

        get_settings.cache_clear()
    except Exception:  # noqa: BLE001 - secrets loading must not expose diagnostics
        pass
    loaded = sorted(set(loaded_names))
    parse_error = _SECRETS_PARSE_ERROR
    if parse_error and "secretnotfound" in parse_error.lower():
        state = "missing"
        parse_error = None
    elif parse_error:
        state = "malformed"
    else:
        state = "loaded" if secrets else "missing"
    localhost_keys = _localhost_keys()
    _SECRETS_DIAGNOSTIC = {
        "state": state,
        "error_type": parse_error,
        "loaded_keys": loaded,
        "localhost_configuration": bool(localhost_keys),
        "localhost_keys": localhost_keys,
    }
    return loaded


def secrets_diagnostic() -> dict[str, Any]:
    """Safe status only: state, exception class name, loaded key names, localhost key names.

    Never returns secret values. `not_loaded` before app startup; `missing` when no
    secrets file/store exists; `malformed` when parsing failed; `loaded` otherwise.
    """
    return dict(_SECRETS_DIAGNOSTIC)


def _localhost_keys() -> list[str]:
    keys: list[str] = []
    for name in ("NEO4J_URI", "LOCAL_LLM_BASE_URL", "OPENAI_BASE_URL"):
        value = os.environ.get(name, "")
        if not value.strip():
            continue
        from streamlit_app.cloud_config import is_local_service_url

        if is_local_service_url(value):
            keys.append(name)
    return sorted(keys)


def _secrets_mapping() -> dict[str, Any]:
    global _SECRETS_PARSE_ERROR
    try:
        import streamlit as st

        raw = st.secrets
        if hasattr(raw, "to_dict"):
            value = raw.to_dict()  # type: ignore[union-attr]
        else:
            value = dict(raw.items()) if hasattr(raw, "items") else dict(raw)
        return value if isinstance(value, dict) else {}
    except Exception as exc:  # noqa: BLE001 - no secrets file / unavailable runtime / malformed secrets
        # Record only the exception class name for a safe diagnostic; never the message/value.
        _SECRETS_PARSE_ERROR = exc.__class__.__name__
        return {}


def _usable(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def _set_if_unset(name: str, value: Any) -> bool:
    existing = os.environ.get(name)
    if existing is not None and existing.strip() != "":
        return False
    os.environ[name] = _secret_to_str(value)
    return True


def _secret_to_str(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)

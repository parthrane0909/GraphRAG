from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

from streamlit_app.cloud_config import (
    ConnectionCheck,
    check_embedding_configuration,
    check_llm_configuration,
    check_neo4j_connection,
    generated_artifacts_status,
    validate_llm_configuration,
    validate_neo4j_configuration,
)
from streamlit_app.secrets import FLAT_SECRET_KEYS, load_streamlit_secrets


class FakeSecrets:
    def __init__(self, data): self.data = data
    def to_dict(self): return self.data


def remote_neo4j(**overrides):
    values = {
        "neo4j_uri": "neo4j+s://graph.example.com",
        "neo4j_user": "remote-user",
        "neo4j_password": "test-only-password",
        "neo4j_database": "neo4j",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def remote_openai(**overrides):
    values = {
        "llm_provider": "openai",
        "llm_model": "fallback",
        "openai_api_key": "test-only-api-key",
        "openai_model": "enabled-model",
        "openai_base_url": "https://llm.example.com/v1",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_flat_streamlit_secrets_map_to_existing_settings(monkeypatch) -> None:
    from app.core.config import get_settings

    for key in FLAT_SECRET_KEYS:
        monkeypatch.delenv(key, raising=False)
    payload = {
        "NEO4J_URI": "neo4j+s://graph.example.com",
        "NEO4J_USER": "remote-user",
        "NEO4J_PASSWORD": "test-only-password",
        "NEO4J_DATABASE": "science",
        "LLM_PROVIDER": "openai",
        "OPENAI_API_KEY": "test-only-api-key",
        "OPENAI_BASE_URL": "https://llm.example.com/v1",
        "OPENAI_MODEL": "enabled-model",
        "UNRELATED_SECRET": "must-not-be-imported",
    }
    import streamlit as streamlit_module

    monkeypatch.setattr(streamlit_module, "secrets", FakeSecrets(payload))
    loaded = load_streamlit_secrets()
    assert loaded == sorted(set(payload) & FLAT_SECRET_KEYS)
    assert "UNRELATED_SECRET" not in os.environ
    s = get_settings()
    assert s.neo4j_uri == payload["NEO4J_URI"]
    assert s.neo4j_database == "science"
    assert s.openai_base_url == payload["OPENAI_BASE_URL"]
    assert s.openai_model == payload["OPENAI_MODEL"]
    assert s.openai_api_key == payload["OPENAI_API_KEY"]
    get_settings.cache_clear()


def test_nested_streamlit_secrets_and_environment_precedence(monkeypatch) -> None:

    for key in FLAT_SECRET_KEYS:
        monkeypatch.delenv(key, raising=False)
    import streamlit as streamlit_module

    monkeypatch.setattr(
        streamlit_module,
        "secrets",
        FakeSecrets({
            "neo4j": {"uri": "neo4j+s://nested.example", "user": "nested", "password": "test", "database": "nested"},
            "openai": {"api_key": "test", "base_url": "https://nested.example/v1", "model": "nested-model"},
            "llm": {"provider": "openai"},
        }),
    )
    loaded = load_streamlit_secrets()
    assert {"NEO4J_URI", "NEO4J_USER", "NEO4J_PASSWORD", "NEO4J_DATABASE"}.issubset(loaded)
    assert os.environ["NEO4J_URI"] == "neo4j+s://nested.example"
    assert os.environ["OPENAI_MODEL"] == "nested-model"

    # Fresh process explicit env wins over secrets; nothing was printed.
    monkeypatch.setenv("NEO4J_URI", "neo4j+s://environment.example")
    monkeypatch.setattr(streamlit_module, "secrets", FakeSecrets({"NEO4J_URI": "neo4j+s://secret.example"}))
    assert "NEO4J_URI" not in load_streamlit_secrets()
    assert os.environ["NEO4J_URI"] == "neo4j+s://environment.example"


def test_missing_malformed_or_empty_secrets_safe(monkeypatch) -> None:
    import streamlit_app.secrets as secrets_module

    monkeypatch.setattr(secrets_module, "_secrets_mapping", dict)
    assert load_streamlit_secrets() == []
    check = check_llm_configuration(remote_openai(openai_api_key=""), require_remote=True)
    assert isinstance(check, ConnectionCheck) and not check.ok
    rendered = repr(check.as_dict())
    assert "test-only-api-key" not in rendered and "test-only-password" not in rendered


@pytest.mark.parametrize("uri", ["localhost", "bolt://localhost:7687", "bolt://127.0.0.1:7687", "not a uri", "ftp://example.com"])
def test_invalid_or_local_neo4j_rejected(uri: str) -> None:
    s = remote_neo4j(neo4j_uri=uri)
    cloud_errors = validate_neo4j_configuration(s, require_remote=True)
    assert cloud_errors
    assert any(
        "localhost" in e
        or "scheme" in e
        or "valid URI" in e
        or "hostname" in e
        or "remotely accessible" in e
        for e in cloud_errors
    )
    if uri in {"bolt://localhost:7687", "bolt://127.0.0.1:7687"}:
        assert validate_neo4j_configuration(s, require_remote=False) == []


def test_valid_remote_neo4j_and_tls_configuration() -> None:
    s = remote_neo4j(neo4j_uri="neo4j+s://graph.example.com")
    assert validate_neo4j_configuration(s) == []
    assert validate_neo4j_configuration(s, require_remote=True) == []
    assert validate_neo4j_configuration(remote_neo4j(neo4j_uri="bolt://localhost:7687"), require_remote=False) == []
    local_cloud = validate_neo4j_configuration(remote_neo4j(neo4j_uri="bolt://localhost:7687"), require_remote=True)
    assert any("localhost" in e for e in local_cloud)
    credentials_in_uri = validate_neo4j_configuration(remote_neo4j(neo4j_uri="neo4j+s://user:pass@graph.example.com"))
    assert any("Do not put credentials" in e for e in credentials_in_uri)


def test_real_local_neo4j_connection_check_without_mutation(monkeypatch) -> None:
    # Real local check only when explicitly selected by test environment; ordinary unit runs don't require Neo4j.
    if os.environ.get("GRAPHRAG_TEST_NEO4J") != "1":
        pytest.skip("Real Neo4j check opt-in; no cloud claim")
    from app.core.config import get_settings

    for key in ("NEO4J_URI", "NEO4J_USER", "NEO4J_PASSWORD", "NEO4J_DATABASE"):
        monkeypatch.delenv(key, raising=False)
    get_settings.cache_clear()  # earlier tests restore env; don't reuse their cached synthetic settings
    check = check_neo4j_connection()
    assert check.ok, check.errors
    get_settings.cache_clear()


def test_openai_compatible_remote_llm_configuration() -> None:
    valid = remote_openai()
    assert validate_llm_configuration(valid) == []
    assert validate_llm_configuration(valid, require_remote=True) == []
    assert check_llm_configuration(valid, require_remote=True).ok

    for field, env_name in (
        ("openai_api_key", "OPENAI_API_KEY"),
        ("openai_base_url", "OPENAI_BASE_URL"),
        ("openai_model", "OPENAI_MODEL"),
    ):
        bad = remote_openai(**{field: ""})
        if field == "openai_model":
            bad.llm_model = ""  # OPENAI_MODEL + LLM_MODEL both unavailable
        check = check_llm_configuration(bad, require_remote=True)
        assert not check.ok
        assert any(env_name in e for e in check.errors), (field, check.errors)
        assert repr(check.as_dict()).count("test-only-api-key") == 0

    local_base = remote_openai(openai_base_url="http://localhost:11434/v1")
    assert not check_llm_configuration(local_base, require_remote=True).ok
    assert check_llm_configuration(local_base).ok


def test_local_ollama_tgi_and_remote_openai_compatible_configuration() -> None:
    local = SimpleNamespace(
        llm_provider="local",
        llm_model="qwen2.5:0.5b",
        local_llm_base_url="http://localhost:11434/v1",
        local_llm_model="qwen2.5:0.5b",
    )
    assert check_llm_configuration(local).ok
    assert not check_llm_configuration(local, require_remote=True).ok

    remote_local = SimpleNamespace(
        llm_provider="local",
        llm_model="x",
        local_llm_base_url="https://ollama.example.com/v1",
        local_llm_model="model",
        local_llm_api_key="optional-secret",
    )
    assert check_llm_configuration(remote_local, require_remote=True).ok

    tgi = SimpleNamespace(llm_provider="tgi", llm_model="x", local_llm_base_url="https://tgi.example.com/v1", local_llm_model="x")
    assert check_llm_configuration(tgi, require_remote=True).ok

    unknown = remote_openai(llm_provider="not-a-provider")
    assert not check_llm_configuration(unknown).ok


def test_embedding_contract_and_optional_real_initialization() -> None:
    settings = SimpleNamespace(embedding_model="sentence-transformers/all-MiniLM-L6-v2", embedding_dimension=384)
    check = check_embedding_configuration(settings)
    assert check.ok and check.details.get("dimension") == 384
    assert not check_embedding_configuration(SimpleNamespace(embedding_model="other", embedding_dimension=384)).ok
    assert not check_embedding_configuration(SimpleNamespace(embedding_model=settings.embedding_model, embedding_dimension=768)).ok


def test_generated_artifacts_only_report_actual_presence() -> None:
    rows = generated_artifacts_status()
    assert rows
    assert all(set(row) == {"artifact", "exists", "location"} for row in rows)
    assert all(isinstance(row["exists"], bool) for row in rows)

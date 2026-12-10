from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

from streamlit_app.cloud_config import (
    ConnectionCheck,
    check_embedding_configuration,
    check_llm_configuration,
    check_neo4j_connection,
    check_neo4j_database,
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
    database = check_neo4j_database()
    assert database.ok, database.errors
    assert database.details.get("database") == "neo4j"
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


class FakeGraphRepo:
    """Read-only fake for index/GDS readiness; records queries and never touches Neo4j."""

    def __init__(self, *, index=None, gds=None, gds_version="2.13.15", gds_fails=False):
        self.index = index
        self.gds = gds
        self.gds_version = gds_version
        self.gds_fails = gds_fails
        self.queries: list[str] = []

    def run(self, query, parameters=None, **kwargs):
        self.queries.append(query)
        if "SHOW INDEXES" in query:
            return [self.index] if self.index else []
        if "gds.list" in query:
            if self.gds_fails:
                raise RuntimeError("procedure not found")
            return [{"available": self.gds or []}]
        if "gds.version" in query:
            return [{"version": self.gds_version}]
        return []

    def diagnose_database(self):
        return {
            "reachable": True,
            "error_type": None,
            "error_category": None,
            "database": "neo4j",
            "message": "Configured Neo4j database accepted a read-only query",
        }

    def close(self):
        pass


def valid_index_row(**overrides):
    row = {
        "name": "chunk_embedding_index",
        "type": "VECTOR",
        "entityType": "NODE",
        "labelsOrTypes": ["Chunk"],
        "properties": ["embedding"],
        "state": "ONLINE",
        "options": {"indexConfig": {"vector.dimensions": 384, "vector.similarity_function": "COSINE"}},
    }
    row.update(overrides)
    return row


def test_vector_index_readiness_exact_contract() -> None:
    from streamlit_app.cloud_config import check_neo4j_vector_index

    settings = SimpleNamespace(vector_index_name="chunk_embedding_index", embedding_dimension=384)
    ok = check_neo4j_vector_index(settings, repo=FakeGraphRepo(index=valid_index_row()))
    assert ok.ok and ok.details["dimension"] == 384 and ok.details["similarity_function"] == "cosine"

    missing = check_neo4j_vector_index(settings, repo=FakeGraphRepo())
    assert not missing.ok and "missing" in missing.message.lower()

    for bad in (
        valid_index_row(type="RANGE"),
        valid_index_row(state="POPULATING"),
        valid_index_row(labelsOrTypes=["Article"]),
        valid_index_row(properties=["text"]),
        valid_index_row(options={"indexConfig": {"vector.dimensions": 768, "vector.similarity_function": "COSINE"}}),
        valid_index_row(options={"indexConfig": {"vector.dimensions": 384, "vector.similarity_function": "EUCLIDEAN"}}),
    ):
        check = check_neo4j_vector_index(settings, repo=FakeGraphRepo(index=bad))
        assert not check.ok, bad


def test_gds_availability_and_missing_procedures() -> None:
    from streamlit_app.cloud_config import check_gds_availability

    required = ["gds.betweenness.stream", "gds.graph.drop", "gds.graph.project.cypher", "gds.pageRank.stream", "gds.util.asNode"]
    ok = check_gds_availability(repo=FakeGraphRepo(gds=required))
    assert ok.ok and ok.details["gds_version"] == "2.13.15"

    missing = check_gds_availability(repo=FakeGraphRepo(gds=required[:-1]))
    assert not missing.ok and "gds.util.asNode" in missing.details["missing"]

    unavailable = check_gds_availability(repo=FakeGraphRepo(gds_fails=True))
    assert not unavailable.ok
    assert any("Aura" in error for error in unavailable.errors)


def test_llm_auth_and_model_are_independent() -> None:
    from streamlit_app.cloud_config import check_llm_authentication, check_llm_model

    missing_key = remote_openai(openai_api_key="")
    assert not check_llm_authentication(missing_key).ok
    assert check_llm_authentication(remote_openai()).ok
    assert not check_llm_authentication(remote_openai(openai_base_url="http://localhost:11434/v1"), require_remote=True).ok

    assert not check_llm_model(remote_openai(openai_model="", llm_model="")).ok
    assert check_llm_model(remote_openai()).ok


def test_llm_live_success_empty_and_safe_failures(monkeypatch) -> None:
    from app.providers.llm.base import LLMResponse
    from streamlit_app import cloud_config

    class Provider:
        name = "fake"

        def __init__(self, text="OK", exc=None):
            self.text = text
            self.exc = exc

        async def generate(self, messages, **kwargs):
            assert kwargs.get("max_tokens") == 1
            if self.exc:
                raise self.exc
            return LLMResponse(text=self.text, model="fake-model", provider="fake", completion_tokens=1, finish_reason="length")

    class RateLimitError(Exception):
        pass

    class AuthenticationError(Exception):
        pass

    def install(provider):
        from app.services import llm_service

        monkeypatch.setattr(llm_service, "get_llm_provider", lambda *a, **k: provider)

    settings = remote_openai(llm_timeout_seconds=1.0)
    install(Provider())
    ok = cloud_config.check_llm_live(settings)
    assert ok.ok and ok.details["model"] == "fake-model"
    assert "test-only-api-key" not in repr(ok.as_dict())

    install(Provider(text=""))
    empty = cloud_config.check_llm_live(settings)
    assert not empty.ok and empty.error_type == "EmptyResponse"

    install(Provider(exc=RateLimitError("secret-ish provider detail")))
    limited = cloud_config.check_llm_live(settings)
    assert not limited.ok and "rate limit" in limited.message.lower()
    assert "secret-ish" not in repr(limited.as_dict())

    install(Provider(exc=AuthenticationError("bad key")))
    denied = cloud_config.check_llm_live(settings)
    assert not denied.ok and "authentication" in denied.message.lower()
    assert "test-only-api-key" not in repr(denied.as_dict())


def test_llm_live_timeout(monkeypatch) -> None:
    import asyncio

    from streamlit_app import cloud_config

    class SlowProvider:
        name = "slow"

        async def generate(self, messages, **kwargs):
            await asyncio.sleep(0.2)

    from app.services import llm_service

    monkeypatch.setattr(llm_service, "get_llm_provider", lambda *a, **k: SlowProvider())
    check = cloud_config.check_llm_live(remote_openai(llm_timeout_seconds=0.01))
    assert not check.ok and check.error_type == "TimeoutError"


def test_embedding_service_status_does_not_initialize(monkeypatch) -> None:
    from streamlit_app.cloud_config import check_embedding_service

    settings = SimpleNamespace(embedding_model="sentence-transformers/all-MiniLM-L6-v2", embedding_dimension=384)
    check = check_embedding_service(settings)
    assert check.details["dimension"] == 384
    assert "downloaded" not in check.message.lower() or "not initialized" in check.message


def test_generated_artifacts_and_independent_deployment_readiness(monkeypatch) -> None:
    from streamlit_app import cloud_config

    artifacts = cloud_config.check_generated_artifacts()
    assert artifacts.component == "Generated artifacts"
    assert set(artifacts.details) == {"present", "missing"}

    for key in ("NEO4J_URI", "NEO4J_USER", "NEO4J_PASSWORD", "NEO4J_DATABASE"):
        monkeypatch.delenv(key, raising=False)
    from app.core.config import get_settings

    get_settings.cache_clear()
    settings = SimpleNamespace(
        neo4j_uri="neo4j+s://graph.example.com",
        neo4j_user="user",
        neo4j_password="test-only-password",
        neo4j_database="neo4j",
        vector_index_name="chunk_embedding_index",
        embedding_dimension=384,
        llm_provider="openai",
        openai_api_key="test-only-api-key",
        openai_base_url="https://llm.example.com/v1",
        openai_model="enabled-model",
        llm_model="enabled-model",
        embedding_model="sentence-transformers/all-MiniLM-L6-v2",
    )
    monkeypatch.setattr(
        cloud_config,
        "check_neo4j_connection",
        lambda *a, **k: cloud_config.ConnectionCheck(ok=True, message="connected", component="Neo4j connectivity"),
    )
    repo = FakeGraphRepo(
        index=valid_index_row(),
        gds=["gds.betweenness.stream", "gds.graph.drop", "gds.graph.project.cypher", "gds.pageRank.stream", "gds.util.asNode"],
    )
    checks = cloud_config.deployment_readiness(settings, require_remote=True, repo=repo)
    components = [check.component for check in checks]
    for required in (
        "Neo4j connectivity",
        "Neo4j database selection",
        "Neo4j vector index",
        "GDS availability",
        "LLM authentication",
        "LLM model availability",
        "Embedding service",
        "Generated artifacts",
    ):
        assert required in components
    assert len({check.component for check in checks}) == len(checks)  # independent rows
    assert all("test-only" not in repr(check.as_dict()) for check in checks)
    get_settings.cache_clear()


def test_neo4j_error_classification_is_safe() -> None:
    from app.repositories.neo4j_repository import classify_neo4j_error

    class AuthError(Exception):
        pass

    class ServiceUnavailable(Exception):
        pass

    class ConfigurationError(Exception):
        pass

    class DatabaseError(Exception):
        pass

    assert classify_neo4j_error(AuthError("password=secret"))["category"] == "authentication"
    assert classify_neo4j_error(ServiceUnavailable("bolt://user:pass@host"))["category"] == "network"
    assert classify_neo4j_error(ConfigurationError("bad scheme"))["category"] == "configuration"
    assert classify_neo4j_error(DatabaseError("missing database"))["category"] == "database"
    assert classify_neo4j_error(TimeoutError())["category"] == "timeout"
    assert classify_neo4j_error(OSError("connection refused"))["category"] == "network"
    for exc in (AuthError("password=secret"), ServiceUnavailable("bolt://user:pass@host")):
        classified = classify_neo4j_error(exc)
        assert "secret" not in repr(classified).lower()
        assert "user:pass" not in repr(classified)


class FakeDatabaseRepo:
    def __init__(self, result): self.result = result
    def diagnose_database(self): return self.result


def test_database_selection_is_separate_and_read_only_classification() -> None:
    from streamlit_app.cloud_config import check_neo4j_database

    ok = check_neo4j_database(repo=FakeDatabaseRepo({
        "reachable": True, "error_type": None, "error_category": None,
        "database": "neo4j", "message": "Configured Neo4j database accepted a read-only query",
    }))
    assert ok.ok and ok.component == "Neo4j database selection"
    assert ok.details["database"] == "neo4j"

    bad = check_neo4j_database(repo=FakeDatabaseRepo({
        "reachable": False, "error_type": "ClientError", "error_category": "database",
        "database": "wrong", "message": "Neo4j database selection failed.",
    }))
    assert not bad.ok and bad.details["error_category"] == "database"
    assert "wrong" in repr(bad.as_dict())
    assert "password" not in repr(bad.as_dict()).lower()


class RaisingSecrets:
    def __init__(self, exc): self.exc = exc
    def to_dict(self): raise self.exc


def test_missing_and_malformed_secrets_are_visible_without_values(monkeypatch) -> None:
    import streamlit as streamlit_module

    from streamlit_app import secrets as secrets_module

    class StreamlitSecretNotFoundError(Exception):
        pass

    monkeypatch.setattr(streamlit_module, "secrets", RaisingSecrets(StreamlitSecretNotFoundError("no file")))
    secrets_module.load_streamlit_secrets()
    missing = secrets_module.secrets_diagnostic()
    assert missing["state"] == "missing" and missing["error_type"] is None
    assert "no file" not in repr(missing)

    monkeypatch.setattr(streamlit_module, "secrets", RaisingSecrets(RuntimeError("malformed TOML secret-value")))
    secrets_module.load_streamlit_secrets()
    malformed = secrets_module.secrets_diagnostic()
    assert malformed["state"] == "malformed" and malformed["error_type"] == "RuntimeError"
    assert "malformed TOML secret-value" not in repr(malformed)


def test_secrets_diagnostic_detects_localhost_without_printing_value(monkeypatch) -> None:
    import streamlit as streamlit_module

    from streamlit_app import secrets as secrets_module

    for key in ("NEO4J_URI", "LOCAL_LLM_BASE_URL", "OPENAI_BASE_URL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
    monkeypatch.setattr(streamlit_module, "secrets", FakeSecrets({}))
    secrets_module.load_streamlit_secrets()
    diagnostic = secrets_module.secrets_diagnostic()
    assert diagnostic["localhost_configuration"] is True
    assert diagnostic["localhost_keys"] == ["NEO4J_URI"]
    assert "bolt://localhost:7687" not in repr(diagnostic)


def test_llm_health_is_configured_not_connected_from_key_presence(monkeypatch) -> None:
    import asyncio

    from streamlit_app.services import health_service

    settings = SimpleNamespace(
        llm_provider="openai",
        openai_model="verified-model",
        llm_model="fallback",
        openai_api_key="test-only-key",
        openai_base_url="https://api.groq.com/openai/v1",
        local_llm_base_url="http://localhost:11434/v1",
    )
    monkeypatch.setattr(health_service, "get_settings", lambda: settings)
    result = asyncio.run(health_service._llm_status())
    assert result["provider_label"] == "Groq"
    assert result["status"] == "configured"
    assert result["live_verified"] is False
    assert "test-only-key" not in repr(result)


def test_embedding_health_lazy_is_configured_not_degraded(monkeypatch) -> None:
    from streamlit_app.services import health_service

    class LazyEmbedding:
        def is_loaded(self): return False
        def state(self): return "not_initialized"
        def last_error_type(self): return None

    monkeypatch.setattr(health_service, "embedding_service", LazyEmbedding())
    monkeypatch.setattr(
        health_service,
        "get_settings",
        lambda: SimpleNamespace(embedding_model="sentence-transformers/all-MiniLM-L6-v2", embedding_dimension=384, embedding_batch_size=64),
    )
    status = health_service._embedding_status()
    assert status["status"] == "configured"
    assert status["reachable"] is True
    assert status["loaded"] is False

    class FailedEmbedding(LazyEmbedding):
        def state(self): return "failed"
        def last_error_type(self): return "RuntimeError"

    monkeypatch.setattr(health_service, "embedding_service", FailedEmbedding())
    failed = health_service._embedding_status()
    assert failed["status"] == "failed"
    assert failed["reachable"] is False
    assert failed["last_error_type"] == "RuntimeError"

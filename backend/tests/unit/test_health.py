"""Inc 1: app renders, health endpoint, config, error envelope."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import sanitize
from app.main import create_app


def test_health_endpoint() -> None:
    client = TestClient(create_app())
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "app" in body


def test_unknown_route_returns_json_error() -> None:
    client = TestClient(create_app(), raise_server_exceptions=False)
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404


def test_settings_defaults_no_secrets_required() -> None:
    s = Settings()
    assert s.embedding_model == "sentence-transformers/all-MiniLM-L6-v2"
    assert s.embedding_dimension == 384
    assert s.semantic_similarity_threshold == 0.85
    assert s.fixed_chunk_tokens == 100
    assert s.fixed_chunk_overlap == 0
    assert s.retrieval_top_k == 5
    assert s.graph_expansion_depth == 2
    assert s.fusion_alpha == 0.7
    assert s.fusion_beta == 0.3
    assert s.dataset_sample_size == 5000
    assert s.random_seed == 42


def test_sanitize_redacts_secrets() -> None:
    msg = "connecting bolt://neo4j:supersecret@localhost api_key=ABC123 bearer TOKENXYZ"
    out = sanitize(msg)
    assert "supersecret" not in out
    assert "ABC123" not in out
    assert "TOKENXYZ" not in out
    assert "***REDACTED***" in out


def test_no_unexpected_authentication_required_on_core_api() -> None:
    client = TestClient(create_app())
    assert client.get("/api/v1/health", headers={"Authorization": "Bearer invalid"}).status_code == 200
    # Validation (not authorization) is the only rejection for a malformed request.
    r = client.post("/api/v1/retrieval/query", json={"query": "", "top_k": 1})
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "VALIDATION_ERROR" and body["message"]
    assert r.status_code != 401


def test_invalid_payload_does_not_leak_secrets() -> None:
    client = TestClient(create_app(), raise_server_exceptions=False)
    secret = "super-secret-password"
    r = client.post("/api/v1/retrieval/query", json={"query": secret, "top_k": -1})
    assert r.status_code == 422
    assert secret not in r.text

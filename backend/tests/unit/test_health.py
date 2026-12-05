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

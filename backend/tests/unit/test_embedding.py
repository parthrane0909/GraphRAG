"""Embedding dimension + model identity."""

from __future__ import annotations

import numpy as np
import pytest

from app.services.embedding_service import embedding_service


def test_embedding_model_and_dimension() -> None:
    assert embedding_service.model_name == "sentence-transformers/all-MiniLM-L6-v2"
    assert embedding_service.dimension == 384
    emb = embedding_service.encode(["scientific literature", "protein folding"])
    assert emb.shape == (2, 384)
    assert emb.dtype == np.float32
    assert np.isfinite(emb).all()


def test_embedding_empty_and_single() -> None:
    assert embedding_service.encode([]).shape == (0, 384)
    assert embedding_service.encode(["x"]).shape == (1, 384)


def test_embedding_batch_size_no_recompute_cache() -> None:
    a = embedding_service.encode(["same text"], batch_size=8)
    b = embedding_service.encode(["same text"], batch_size=1)
    np.testing.assert_allclose(a, b, rtol=1e-4, atol=1e-5)


def test_cpu_fallback_when_accelerated_init_fails(monkeypatch) -> None:
    import app.services.embedding_service as em

    service = em.EmbeddingService()
    monkeypatch.setattr(em, "_preferred_device", lambda: "cuda")
    calls: list[str] = []

    class FakeSentenceTransformer:
        def __init__(self, name: str, *, device: str) -> None:
            calls.append(device)
            if device != "cpu":
                raise RuntimeError("CUDA unavailable")

    import sentence_transformers

    monkeypatch.setattr(sentence_transformers, "SentenceTransformer", FakeSentenceTransformer)
    model = service._ensure_model()
    assert isinstance(model, FakeSentenceTransformer)
    assert calls == ["cuda", "cpu"]


def test_lazy_state_is_not_a_failure_and_fake_model_reports_connected(monkeypatch) -> None:
    import app.services.embedding_service as em

    service = em.EmbeddingService()
    assert service.state() == "not_initialized"
    assert service.last_error_type() is None

    class FakeModel:
        device = "cpu"

        def encode(self, texts, **kwargs):
            return np.zeros((len(texts), 384), dtype=np.float32)

    import sentence_transformers

    monkeypatch.setattr(sentence_transformers, "SentenceTransformer", lambda name, *, device: FakeModel())
    result = service.encode(["scientific literature"])
    assert result.shape == (1, 384)
    assert service.state() == "connected"
    assert service.last_error_type() is None


def test_embedding_failure_state_is_recorded_without_raw_message(monkeypatch) -> None:
    import app.services.embedding_service as em
    from app.core.exceptions import EmbeddingError

    service = em.EmbeddingService()

    class FailingModel:
        device = "cpu"

        def encode(self, texts, **kwargs):
            raise RuntimeError("provider detail must not become state")

    import sentence_transformers

    monkeypatch.setattr(sentence_transformers, "SentenceTransformer", lambda name, *, device: FailingModel())
    with pytest.raises(EmbeddingError):
        service.encode(["x"])
    assert service.state() == "failed"
    assert service.last_error_type() == "RuntimeError"


def test_dimension_mismatch_is_a_contract_failure(monkeypatch) -> None:
    import app.services.embedding_service as em
    from app.core.exceptions import EmbeddingError

    service = em.EmbeddingService()

    class WrongDimension:
        device = "cpu"

        def encode(self, texts, **kwargs):
            return np.zeros((len(texts), 383), dtype=np.float32)

    import sentence_transformers

    monkeypatch.setattr(sentence_transformers, "SentenceTransformer", lambda name, *, device: WrongDimension())
    with pytest.raises(EmbeddingError):
        service.encode(["x"])
    assert service.state() == "failed"
    assert service.last_error_type() == "DimensionMismatch"

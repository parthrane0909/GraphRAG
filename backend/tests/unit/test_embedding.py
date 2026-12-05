"""Embedding dimension + model identity."""

from __future__ import annotations

import numpy as np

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

"""Projection + plotting smoke (real arrays, tiny)."""

from __future__ import annotations

import numpy as np

from app.services.visualization_service import plot_embeddings, project_2d


def test_project_2d_shape_tsne() -> None:
    rng = np.random.RandomState(0)
    emb = rng.rand(20, 384).astype(np.float32)
    out = project_2d(emb, method="tsne", seed=42)
    assert out.shape == (20, 2)
    assert np.isfinite(out).all()


def test_project_2d_single() -> None:
    assert project_2d(np.ones((1, 384), dtype=np.float32)).shape == (1, 2)


def test_plot_embeddings_writes(tmp_path) -> None:
    rng = np.random.RandomState(0)
    emb = rng.rand(15, 384).astype(np.float32)
    labels = [i % 3 for i in range(15)]
    p = plot_embeddings(emb, labels, "test", tmp_path / "p.png", method="tsne", seed=42)
    assert p.exists() and p.stat().st_size > 0

"""Embedding projection visualization (UMAP / t-SNE). Real data only."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)


def project_2d(emb: np.ndarray, method: str = "umap", seed: int = 42) -> np.ndarray:
    """Project (n,384) -> (n,2). UMAP preferred; t-SNE fallback. Deterministic seed."""
    emb = np.asarray(emb, dtype=np.float32)
    n = emb.shape[0]
    if n == 1:
        return np.zeros((1, 2), dtype=np.float32)
    if method == "tsne":
        from sklearn.manifold import TSNE

        perplexity = max(1, min(30, n - 1))
        return TSNE(n_components=2, random_state=seed, perplexity=perplexity, init="pca").fit_transform(emb)
    try:
        import umap

        reducer = umap.UMAP(n_components=2, random_state=seed, n_neighbors=max(2, min(15, n - 1)))
        return reducer.fit_transform(emb)
    except Exception as exc:  # noqa: BLE001
        logger.warning("UMAP failed (%s); falling back to t-SNE", exc)
        return project_2d(emb, method="tsne", seed=seed)


def plot_embeddings(
    emb: np.ndarray,
    labels: list[int] | list[str] | None,
    title: str,
    out_path: Path,
    *,
    method: str = "umap",
    seed: int = 42,
    max_points: int = 4000,
) -> Path:
    """Scatter plot with cluster coloring. Saves PNG. Samples for plotting if huge."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    emb = np.asarray(emb, dtype=np.float32)
    labs = np.array(labels if labels is not None else [0] * emb.shape[0])
    if emb.shape[0] > max_points:
        rng = np.random.RandomState(seed)
        sel = rng.choice(emb.shape[0], max_points, replace=False)
        emb = emb[sel]
        labs = labs[sel]
    coords = project_2d(emb, method=method, seed=seed)
    fig, ax = plt.subplots(figsize=(9, 7))
    # stable color mapping
    uniq = sorted({str(x) for x in labs})
    cmap = plt.get_cmap("tab20")
    for i, u in enumerate(uniq):
        mask = np.array([str(x) == u for x in labs])
        ax.scatter(coords[mask, 0], coords[mask, 1], s=6, alpha=0.7, label=u, color=cmap(i % 20))
    ax.set_title(title)
    ax.set_xlabel("dim 1")
    ax.set_ylabel("dim 2")
    ax.legend(markerscale=2, fontsize=7, loc="best", ncol=2)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    logger.info("Wrote embedding projection %s", out_path)
    return out_path

"""Retrieval fusion + optional GDS centrality reranking."""

from __future__ import annotations

from app.core.config import get_settings
from app.models.retrieval import RetrievedChunk


def fuse_score(similarity: float, graph_relevance: float, alpha: float, beta: float) -> float:
    """S(c) = alpha*V(c) + beta*G(c); alpha + beta = 1 (validated)."""
    if abs((alpha + beta) - 1.0) > 1e-6:
        raise ValueError(f"alpha + beta must equal 1; got {alpha} + {beta}")
    return alpha * similarity + beta * graph_relevance


def graph_relevance(distance: int | None) -> float:
    """G(c) = 1 / (1 + d(c)). Seeds d=0 -> 1. Unknown -> 1."""
    if distance is None:
        return 1.0
    return 1.0 / (1.0 + max(0, distance))


def normalize_similarity(cosine: float) -> float:
    """Map cosine [-1,1] -> [0,1] V(c)."""
    return (cosine + 1.0) / 2.0


def rank(chunks: list[RetrievedChunk], alpha: float, beta: float) -> list[RetrievedChunk]:
    for c in chunks:
        c.score = fuse_score(c.similarity_score, c.graph_relevance, alpha, beta)
    return sorted(chunks, key=lambda c: (c.score, c.similarity_score), reverse=True)


def apply_centrality(chunks: list[RetrievedChunk], centrality: dict[str, float], lam: float) -> list[RetrievedChunk]:
    """S_final(c) = lambda*S_retrieval(c) + (1-lambda)*C(c). C normalized [0,1]."""
    vals = list(centrality.values())
    lo, hi = (min(vals), max(vals)) if vals else (0.0, 0.0)
    rng = hi - lo
    for c in chunks:
        raw = centrality.get(c.chunk_id, 0.0)
        c.centrality = (raw - lo) / rng if rng > 0 else 0.0
        base = c.score
        c.final_score = lam * base + (1.0 - lam) * c.centrality
    return sorted(chunks, key=lambda c: (c.final_score or 0.0, c.score), reverse=True)


def fusion_params() -> tuple[float, float]:
    s = get_settings()
    a, b = s.fusion_alpha, s.fusion_beta
    if abs((a + b) - 1.0) > 1e-6:
        raise ValueError(f"FUSION_ALPHA + FUSION_BETA must equal 1; got {a}+{b}")
    return a, b

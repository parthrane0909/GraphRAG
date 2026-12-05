"""API request schemas (Pydantic v2)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChunkingRunRequest(BaseModel):
    strategy: str = "all"  # all | fixed_token | sentence | semantic
    sample_size: int | None = None
    clusterer: str = "hdbscan"  # hdbscan | agglomerative
    n_clusters: int | None = None


class DatasetPrepareRequest(BaseModel):
    sample_size: int | None = None
    seed: int | None = None


class GraphIngestRequest(BaseModel):
    chunks_name: str = "semantic"  # fixed_token | sentence | semantic
    batch_size: int | None = None
    reset: bool = False
    skip_similarity: bool = False


class RetrievalQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=8000)
    top_k: int = Field(default=5, ge=1, le=100)
    expand_graph: bool = True
    alpha: float | None = None
    beta: float | None = None


class GenerationAnswerRequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000)
    top_k: int = Field(default=5, ge=1, le=100)
    expand_graph: bool = True
    decompose: bool = False
    graph_rerank: bool = False


class QueryDecomposeRequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000)
    force: bool | None = None


class EvaluationRunRequest(BaseModel):
    limit: int | None = None
    baseline: str | None = None  # None | fixed_token
    baseline_disable_expand: bool = False
    skip_bertscore: bool = False

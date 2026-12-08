"""Retrieval contract."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class GraphExpansionStatus(str, Enum):
    DISABLED = "DISABLED"          # expand_graph=false
    SUCCESS = "SUCCESS"            # graph expansion ran
    EMPTY = "EMPTY"                # ran but no extra chunks found
    FAILED = "FAILED"              # graph expansion failed; vector results preserved + reported


class RetrievedChunk(BaseModel):
    chunk_id: str
    article_id: str
    text: str
    article_title: str | None = None
    article_pub_date: str | None = None
    similarity_score: float          # V(c): normalized vector similarity [0,1]
    graph_relevance: float           # G(c): normalized graph relevance, 1/(1+d)
    graph_distance: int | None = None
    score: float                     # S(c) = alpha*V + beta*G
    source: str = "vector"           # vector | graph | both
    centrality: float | None = None
    final_score: float | None = None  # set by centrality reranking when applied


class RetrievalResponse(BaseModel):
    query: str
    top_k: int
    expand_graph: bool
    alpha: float
    beta: float
    initial_vector_results: list[RetrievedChunk] = Field(default_factory=list)
    graph_expanded_results: list[RetrievedChunk] = Field(default_factory=list)
    final_ranked_chunks: list[RetrievedChunk] = Field(default_factory=list)
    source_article_ids: list[str] = Field(default_factory=list)
    chunk_ids: list[str] = Field(default_factory=list)
    graph_expansion_status: GraphExpansionStatus = GraphExpansionStatus.DISABLED
    graph_expansion_error: str | None = None
    subqueries: list[str] | None = None  # set when query decomposition used

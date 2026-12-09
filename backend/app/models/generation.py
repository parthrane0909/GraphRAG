"""Generation contract."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.models.retrieval import GraphExpansionStatus, RetrievalResponse


class AnswerCitation(BaseModel):
    article_id: str
    chunk_id: str
    quote: str | None = None
    score: float | None = None


class GenerationResponse(BaseModel):
    question: str
    answer: str
    citations: list[AnswerCitation] = Field(default_factory=list)
    source_article_ids: list[str] = Field(default_factory=list)
    chunk_ids: list[str] = Field(default_factory=list)
    evidence_count: int = 0
    insufficient_evidence: bool = False
    model: str | None = None
    provider: str | None = None
    graph_expansion_status: GraphExpansionStatus | None = None
    subqueries: list[str] | None = None
    retrieval: RetrievalResponse | None = None
    timing: dict[str, Any] | None = None  # per-request monotonic phase timings (no content)

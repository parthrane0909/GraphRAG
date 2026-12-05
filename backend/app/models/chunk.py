"""Chunk domain model. Required fields + separable internal provenance."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Chunk(BaseModel):
    # --- required output contract [DOC] ---
    article_id: str
    chunk_id: str
    text: str
    strategy: str  # fixed_token | sentence | semantic

    # --- internal provenance (stored separately from required contract) ---
    sentence_indices: list[int] = Field(default_factory=list)
    sentence_start: int | None = None
    sentence_end: int | None = None
    token_start: int | None = None
    token_end: int | None = None
    cluster_id: int | None = None
    is_noise: bool = False
    chunk_index: int = 0
    embedding: list[float] | None = None

    def required(self) -> dict[str, object]:
        return {
            "article_id": self.article_id,
            "chunk_id": self.chunk_id,
            "text": self.text,
            "strategy": self.strategy,
        }

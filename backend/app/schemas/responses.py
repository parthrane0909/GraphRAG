"""API response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str
    detail: object | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class JobResponse(BaseModel):
    job_id: str
    status: str  # accepted
    kind: str
    message: str


class ChunkSummary(BaseModel):
    chunk_id: str
    article_id: str
    strategy: str
    text: str
    token_len: int | None = None


class ChunkListResponse(BaseModel):
    total: int
    items: list[ChunkSummary] = Field(default_factory=list)

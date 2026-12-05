"""Entity domain model."""

from __future__ import annotations

from pydantic import BaseModel


class Entity(BaseModel):
    name: str  # conservatively normalized
    type: str
    surface_form: str | None = None  # original extracted text
    source_article_id: str | None = None
    source_chunk_id: str | None = None

    def key(self) -> tuple[str, str]:
        return (self.name, self.type)

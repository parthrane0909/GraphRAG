"""Article domain model."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Article(BaseModel):
    """A scientific article. article_id is stable; never fabricated.

    `pmid` is the PubMed ID if known (recovered/preserved); absent otherwise.
    `title`/`pub_date` are null when the source does not provide them (never fabricated).
    """

    article_id: str
    title: str | None = None
    pub_date: str | None = None
    abstract: str = ""
    section_names: list[str] = Field(default_factory=list)
    source_dataset: str | None = None
    source_id_raw: str | None = None
    pmid: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)

"""Scientific entity extraction (SciSpacy -> spaCy fallback) + conservative normalization."""

from __future__ import annotations

import re

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.entity import Entity

logger = get_logger(__name__)

_WS = re.compile(r"\s+")
_LEADING_ARTICLES = re.compile(r"^(the|a|an)\s+", re.IGNORECASE)
_TRAILING_POSSESSIVE = re.compile(r"['’]s\b", re.IGNORECASE)
_STRIP_CHARS = " \t\r\n.,;:!?()[]{}\"'`"
# labels to ignore (not scientific entities); scispacy scientific models emit only entity types,
# but spaCy fallback emits ORG/PERSON/etc. We keep all NER entities but drop empty/noise.
_DROP_LABELS = {"O", ""}


def normalize_entity_name(name: str) -> str:
    """Conservative normalization. Does NOT aggressively merge distinct entities.

    - trim + collapse whitespace
    - strip surrounding punctuation
    - remove a single leading article
    - remove possessive 's
    - case-fold to lowercase for a stable match key
    - drop a trailing standalone parenthetical abbreviation shell like "(X)" retaining inner
    """
    s = _WS.sub(" ", name or "").strip().strip(_STRIP_CHARS).strip()
    s = _TRAILING_POSSESSIVE.sub("", s).strip()
    s = _LEADING_ARTICLES.sub("", s).strip()
    s = s.casefold()
    s = _WS.sub(" ", s).strip().strip(_STRIP_CHARS).strip()
    return s


class EntityExtractionService:
    def __init__(self) -> None:
        self._nlp = None  # type: ignore[assignment]
        self._backend = "uninitialized"

    def _ensure(self):
        if self._nlp is not None or self._backend == "none":
            return
        import spacy

        s = get_settings()
        for name in (s.scispacy_ner_model, s.spacy_fallback_model):
            try:
                self._nlp = spacy.load(name, disable=["tagger", "lemmatizer", "attribute_ruler"])  # type: ignore[assignment]
                self._backend = name
                logger.info("Entity extraction backend: %s", name)
                return
            except Exception as exc:  # noqa: BLE001
                logger.warning("NER model %s unavailable (%s); trying next", name, exc)
        self._backend = "none"
        self._nlp = None  # type: ignore[assignment]
        logger.error("No scientific NER model available; entity extraction disabled")

    @property
    def backend(self) -> str:
        self._ensure()
        return self._backend

    def extract(self, text: str, *, article_id: str | None = None, chunk_id: str | None = None) -> list[Entity]:
        text = (text or "").strip()
        if not text:
            return []
        self._ensure()
        if self._nlp is None:
            return []
        doc = self._nlp(text)
        entities: list[Entity] = []
        for ent in doc.ents:
            if ent.label_ in _DROP_LABELS:
                continue
            surface = ent.text.strip()
            norm = normalize_entity_name(surface)
            if not norm or len(norm) < 2:
                continue
            entities.append(
                Entity(
                    name=norm,
                    type=ent.label_ or "ENTITY",
                    surface_form=surface,
                    source_article_id=article_id,
                    source_chunk_id=chunk_id,
                )
            )
        return entities

    def extract_batch(self, texts: list[str], **kwargs) -> list[list[Entity]]:
        return [self.extract(t, **kwargs) for t in texts]


def dedupe_entities(entities: list[Entity]) -> list[Entity]:
    seen: set[tuple[str, str]] = set()
    out: list[Entity] = []
    for e in entities:
        if e.key() in seen:
            continue
        seen.add(e.key())
        out.append(e)
    return out


entity_extraction_service = EntityExtractionService()

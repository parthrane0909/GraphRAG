"""Text preprocessing + sentence splitting (consistent, order-preserving)."""

from __future__ import annotations

import re

from app.core.logging import get_logger

logger = get_logger(__name__)

_WS = re.compile(r"\s+")
# Conservative sentence boundary regex used only as a last-resort fallback.
_SENT_FALLBACK = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\"])")


def normalize_whitespace(text: str) -> str:
    return _WS.sub(" ", (text or "")).strip()


class SentenceSplitter:
    """Sentence segmentation. scispacy model -> spaCy fallback -> regex fallback."""

    def __init__(self, model_name: str = "en_core_sci_sm", fallback: str = "en_core_web_sm") -> None:
        self.model_name = model_name
        self.fallback = fallback
        self._nlp = None  # type: ignore[assignment]
        self._backend = "uninitialized"

    def _ensure(self):
        if self._nlp is not None or self._backend == "regex":
            return
        import spacy

        for name in (self.model_name, self.fallback):
            try:
                nlp = spacy.load(name, disable=["ner", "tagger", "lemmatizer", "attribute_ruler"])
                if not nlp.has_pipe("sentencizer") and not nlp.has_pipe("parser"):
                    nlp.add_pipe("sentencizer")
                self._nlp = nlp  # type: ignore[assignment]
                self._backend = name
                logger.info("Sentence splitter backend: %s", name)
                return
            except Exception as exc:  # noqa: BLE001
                logger.warning("spaCy model %s unavailable (%s); trying next", name, exc)
        # last resort
        try:
            import spacy as _spacy

            nlp = _spacy.blank("en")
            nlp.add_pipe("sentencizer")
            self._nlp = nlp  # type: ignore[assignment]
            self._backend = "sentencizer"
        except Exception:  # noqa: BLE001
            self._nlp = None
            self._backend = "regex"
            logger.warning("Using regex sentence fallback")

    def split(self, text: str) -> list[str]:
        """Return ordered, non-empty sentences. Original ordering preserved."""
        text = normalize_whitespace(text)
        if not text:
            return []
        self._ensure()
        if self._nlp is not None:
            doc = self._nlp(text)
            sents = [s.text.strip() for s in doc.sents if s.text.strip()]
            if sents:
                return sents
        return [s.strip() for s in _SENT_FALLBACK.split(text) if s.strip()] or [text]

    @property
    def backend(self) -> str:
        self._ensure()
        return self._backend

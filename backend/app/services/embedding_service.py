"""Sentence embeddings with all-MiniLM-L6-v2 (dim 384). Model reused; batched; validated."""

from __future__ import annotations

import threading

import numpy as np

from app.core.config import get_settings
from app.core.exceptions import EmbeddingError
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    """Wraps SentenceTransformer. Lazy singleton model; thread-safe init."""

    def __init__(self) -> None:
        self._model = None  # type: ignore[assignment]
        # lazy SentenceTransformer
        self._lock = threading.Lock()
        self._model_name: str | None = None

    @property
    def model_name(self) -> str:
        return self._model_name or get_settings().embedding_model

    @property
    def dimension(self) -> int:
        return get_settings().embedding_dimension

    def is_loaded(self) -> bool:
        return self._model is not None

    def _ensure_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    name = get_settings().embedding_model
                    logger.info("Loading embedding model %s", name)
                    try:
                        self._model = SentenceTransformer(name)  # type: ignore[assignment]
                    except Exception as exc:
                        raise EmbeddingError(f"Failed to load embedding model '{name}'", detail=str(exc)) from exc
                    self._model_name = name
        return self._model

    def encode(self, texts: list[str], *, batch_size: int | None = None, normalize: bool = False) -> np.ndarray:
        """Return (n, 384) float32 array. Validates output dimension. Raises EmbeddingError."""
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        model = self._ensure_model()
        bs = batch_size or get_settings().embedding_batch_size
        try:
            emb = model.encode(
                texts,
                batch_size=bs,
                convert_to_numpy=True,
                normalize_embeddings=normalize,
                show_progress_bar=False,
            )
        except Exception as exc:
            raise EmbeddingError("Embedding generation failed", detail=str(exc)) from exc
        arr = np.asarray(emb, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.shape[1] != self.dimension:
            raise EmbeddingError(
                f"Embedding dimension mismatch: got {arr.shape[1]}, expected {self.dimension}"
            )
        return arr

    def embed_one(self, text: str, *, normalize: bool = False) -> list[float]:
        return self.encode([text], normalize=normalize)[0].tolist()


embedding_service = EmbeddingService()

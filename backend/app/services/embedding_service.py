"""Sentence embeddings with all-MiniLM-L6-v2 (dim 384). Model reused; batched; validated."""

from __future__ import annotations

import threading

import numpy as np

from app.core.config import get_settings
from app.core.exceptions import EmbeddingError
from app.core.logging import get_logger
from app.services.latency import measure

logger = get_logger(__name__)


class EmbeddingService:
    """Wraps SentenceTransformer. Lazy singleton model; thread-safe init."""

    def __init__(self) -> None:
        self._model = None  # type: ignore[assignment]
        # lazy SentenceTransformer
        self._lock = threading.Lock()
        self._model_name: str | None = None
        # Process-local lifecycle only; never persisted or shared across workers.
        self._state = "not_initialized"  # not_initialized | initializing | connected | failed
        self._last_error_type: str | None = None

    @property
    def model_name(self) -> str:
        return self._model_name or get_settings().embedding_model

    @property
    def dimension(self) -> int:
        return get_settings().embedding_dimension

    def is_loaded(self) -> bool:
        return self._model is not None

    def state(self) -> str:
        """Lazy lifecycle state; `not_initialized` is not a failure."""
        return self._state

    def last_error_type(self) -> str | None:
        """Safe exception class name only; never an exception message."""
        return self._last_error_type

    def _ensure_model(self):
        if self._model is not None:
            self._state = "connected"
            return self._model
        with self._lock:
            if self._model is not None:
                self._state = "connected"
                return self._model
            from sentence_transformers import SentenceTransformer

            name = get_settings().embedding_model
            logger.info("Loading embedding model %s", name)
            preferred_device = _preferred_device()
            self._state = "initializing"
            self._last_error_type = None
            try:
                with measure("embedding_init"):
                    try:
                        self._model = SentenceTransformer(name, device=preferred_device)  # type: ignore[assignment]
                    except Exception as exc:
                        if preferred_device != "cpu":
                            logger.warning("Accelerated embedding init failed (%s); retrying on CPU", exc)
                            try:
                                self._model = SentenceTransformer(name, device="cpu")  # type: ignore[assignment]
                            except Exception as cpu_exc:
                                raise EmbeddingError(
                                    f"Failed to load embedding model '{name}' on CPU", detail=str(cpu_exc)
                                ) from cpu_exc
                        else:
                            raise EmbeddingError(f"Failed to load embedding model '{name}'", detail=str(exc)) from exc
            except Exception as exc:
                self._state = "failed"
                self._last_error_type = exc.__class__.__name__
                raise
            self._model_name = name
            self._state = "connected"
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
        except Exception as exc:  # noqa: BLE001 - accelerator runtime may need CPU retry
            # Runtime accelerator failures can retry the identical batch on CPU; no data changes.
            try:
                current_device = str(getattr(model, "device", ""))
                if current_device.startswith("cuda") or current_device == "cuda:0":
                    logger.warning("Embedding on accelerator failed (%s); retrying batch on CPU", exc)
                    model.to("cpu")
                    emb = model.encode(texts, batch_size=bs, convert_to_numpy=True,
                                       normalize_embeddings=normalize, show_progress_bar=False)
                else:
                    raise
            except Exception as retry_exc:
                self._state = "failed"
                self._last_error_type = retry_exc.__class__.__name__
                raise EmbeddingError("Embedding generation failed", detail=str(retry_exc)) from retry_exc
        arr = np.asarray(emb, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.shape[1] != self.dimension:
            self._state = "failed"
            self._last_error_type = "DimensionMismatch"
            raise EmbeddingError(
                f"Embedding dimension mismatch: got {arr.shape[1]}, expected {self.dimension}"
            )
        self._state = "connected"
        self._last_error_type = None
        return arr

    def embed_one(self, text: str, *, normalize: bool = False) -> list[float]:
        return self.encode([text], normalize=normalize)[0].tolist()


def _preferred_device() -> str:
    """Use accelerator only when available; CPU always remains a safe fallback."""
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except Exception:  # noqa: BLE001 - torch/CUDA inspection must never block CPU embeddings
        return "cpu"
    return "cpu"


embedding_service = EmbeddingService()

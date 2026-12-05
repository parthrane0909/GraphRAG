"""Three chunking strategies. Order-preserving; noise never silently dropped."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.article import Article
from app.models.chunk import Chunk
from app.services.embedding_service import embedding_service
from app.services.preprocessing_service import SentenceSplitter, normalize_whitespace

logger = get_logger(__name__)

FIXED_TOKEN = "fixed_token"
SENTENCE = "sentence"
SEMANTIC = "semantic"


def _tokenizer():
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(get_settings().embedding_model)


@dataclass
class ChunkingConfig:
    fixed_chunk_tokens: int = 100
    fixed_chunk_overlap: int = 0
    sentence_chunk_token_limit: int = 256
    semantic_min_cluster_size: int = 2
    semantic_min_samples: int | None = 1
    semantic_cluster_selection_epsilon: float = 0.0
    semantic_clusterer: str = "hdbscan"  # hdbscan | agglomerative
    semantic_n_clusters: int | None = None
    semantic_novelty_handling: str = "singleton"  # noise retained; singleton | nearest


class ChunkingService:
    def __init__(self, splitter: SentenceSplitter | None = None) -> None:
        self._splitter = splitter or SentenceSplitter(
            model_name=get_settings().scispacy_sentence_model,
            fallback=get_settings().spacy_fallback_model,
        )
        self._tokenizer = None

    @property
    def tokenizer(self):
        if self._tokenizer is None:
            self._tokenizer = _tokenizer()
        return self._tokenizer

    def config_from_settings(self) -> ChunkingConfig:
        s = get_settings()
        return ChunkingConfig(
            fixed_chunk_tokens=s.fixed_chunk_tokens,
            fixed_chunk_overlap=s.fixed_chunk_overlap,
            sentence_chunk_token_limit=s.sentence_chunk_token_limit,
            semantic_min_cluster_size=s.semantic_min_cluster_size,
            semantic_min_samples=s.semantic_min_samples,
            semantic_cluster_selection_epsilon=s.semantic_cluster_selection_epsilon,
            semantic_clusterer=s.semantic_clusterer,
            semantic_n_clusters=s.semantic_n_clusters,
            semantic_novelty_handling=s.semantic_novelty_handling,
        )

    def chunk_article(self, article: Article, strategy: str, cfg: ChunkingConfig) -> list[Chunk]:
        text = normalize_whitespace(article.abstract or "")
        if not text:
            return []
        if strategy == FIXED_TOKEN:
            return self._fixed_token(article, text, cfg)
        if strategy == SENTENCE:
            return self._sentence(article, text, cfg)
        if strategy == SEMANTIC:
            return self._semantic(article, text, cfg)
        raise ValueError(f"Unknown chunking strategy: {strategy}")

    def chunk_articles(self, articles: list[Article], strategy: str, cfg: ChunkingConfig) -> list[Chunk]:
        out: list[Chunk] = []
        for a in articles:
            out.extend(self.chunk_article(a, strategy, cfg))
        return out

    # ---- Strategy 1: fixed-token baseline (exactly N tokens, no overlap) ----
    def _fixed_token(self, article: Article, text: str, cfg: ChunkingConfig) -> list[Chunk]:
        n = cfg.fixed_chunk_tokens
        overlap = cfg.fixed_chunk_overlap
        if n <= 0:
            raise ValueError("fixed_chunk_tokens must be > 0")
        ids = self.tokenizer.encode(text, add_special_tokens=False)
        if not ids:
            return []
        step = max(1, n - overlap)
        chunks: list[Chunk] = []
        seq = 0
        for start in range(0, len(ids), step):
            piece = ids[start : start + n]
            if not piece:
                break
            piece_text = self.tokenizer.decode(piece, skip_special_tokens=True, clean_up_tokenization_spaces=True).strip()
            if not piece_text:
                continue
            chunks.append(
                Chunk(
                    article_id=article.article_id,
                    chunk_id=_chunk_id(article.article_id, FIXED_TOKEN, seq),
                    text=piece_text,
                    strategy=FIXED_TOKEN,
                    token_start=start,
                    token_end=start + len(piece),
                    chunk_index=seq,
                )
            )
            seq += 1
            if start + n >= len(ids):
                break
        return chunks

    # ---- Strategy 2: sentence-boundary ----
    def _sentence(self, article: Article, text: str, cfg: ChunkingConfig) -> list[Chunk]:
        limit = cfg.sentence_chunk_token_limit
        if limit <= 0:
            raise ValueError("sentence_chunk_token_limit must be > 0")
        sents = self._splitter.split(text)
        chunks: list[Chunk] = []
        cur: list[str] = []
        cur_idx: list[int] = []
        cur_tokens = 0
        seq = 0

        def flush() -> None:
            nonlocal cur, cur_idx, cur_tokens, seq
            if not cur:
                return
            chunks.append(
                Chunk(
                    article_id=article.article_id,
                    chunk_id=_chunk_id(article.article_id, SENTENCE, seq),
                    text=" ".join(cur).strip(),
                    strategy=SENTENCE,
                    sentence_indices=list(cur_idx),
                    sentence_start=cur_idx[0],
                    sentence_end=cur_idx[-1],
                    chunk_index=seq,
                )
            )
            seq += 1
            cur, cur_idx, cur_tokens = [], [], 0

        for i, sent in enumerate(sents):
            n_tok = len(self.tokenizer.encode(sent, add_special_tokens=False))
            if cur and cur_tokens + n_tok > limit:
                flush()  # keep boundaries intact; don't split a sentence
            cur.append(sent)
            cur_idx.append(i)
            cur_tokens += n_tok
            if cur_tokens >= limit:
                flush()
        flush()  # preserve final incomplete chunk
        return chunks

    # ---- Strategy 3: semantic clustering ----
    def _semantic(self, article: Article, text: str, cfg: ChunkingConfig) -> list[Chunk]:
        sents = self._splitter.split(text)
        if not sents:
            return []
        if len(sents) == 1:
            return [Chunk(article_id=article.article_id, chunk_id=_chunk_id(article.article_id, SEMANTIC, 0),
                          text=sents[0], strategy=SEMANTIC, sentence_indices=[0], sentence_start=0,
                          sentence_end=0, cluster_id=0, chunk_index=0)]
        emb = embedding_service.encode(sents, normalize=True)
        labels = _cluster(emb, cfg)
        n = len(sents)

        # assign noise (-1): retain as singleton OR merge into nearest cluster (never drop)
        if cfg.semantic_novelty_handling == "nearest":
            labels = _attach_noise_to_nearest(emb, labels)

        clusters: dict[int, list[int]] = {}
        for i, lab in enumerate(labels):
            clusters.setdefault(int(lab), []).append(i)

        chunks: list[Chunk] = []
        seq = 0
        # deterministic chunk order: by first sentence index in cluster
        for lab, idxs in sorted(clusters.items(), key=lambda kv: min(kv[1])):
            idxs_sorted = sorted(idxs)  # restore original sentence order inside cluster
            ordered_text = " ".join(sents[i] for i in idxs_sorted).strip()
            chunks.append(
                Chunk(
                    article_id=article.article_id,
                    chunk_id=_chunk_id(article.article_id, SEMANTIC, seq),
                    text=ordered_text,
                    strategy=SEMANTIC,
                    sentence_indices=idxs_sorted,
                    sentence_start=idxs_sorted[0],
                    sentence_end=idxs_sorted[-1],
                    cluster_id=(lab if lab >= 0 else None),
                    is_noise=(lab == -1),
                    chunk_index=seq,
                )
            )
            seq += 1
        # safety: guarantee no sentence lost
        covered = sorted(i for idxs in clusters.values() for i in idxs)
        if covered != list(range(n)):
            logger.error("Semantic chunking dropped sentences for article %s; recovering", article.article_id)
            missing = [i for i in range(n) if i not in set(covered)]
            for i in missing:
                chunks.append(Chunk(article_id=article.article_id, chunk_id=_chunk_id(article.article_id, SEMANTIC, seq),
                                    text=sents[i], strategy=SEMANTIC, sentence_indices=[i], sentence_start=i,
                                    sentence_end=i, is_noise=True, chunk_index=seq))
                seq += 1
        return chunks


def _cluster(emb: np.ndarray, cfg: ChunkingConfig) -> list[int]:
    if cfg.semantic_clusterer == "agglomerative":
        from sklearn.cluster import AgglomerativeClustering

        n = len(emb)
        k = cfg.semantic_n_clusters
        if k is not None:
            k = max(1, min(k, n))
            model = AgglomerativeClustering(n_clusters=k, metric="cosine", linkage="average")
        else:
            model = AgglomerativeClustering(n_clusters=None, distance_threshold=0.5, metric="cosine", linkage="average")
        return model.fit_predict(emb).tolist()
    # HDBSCAN (recommended default)
    import hdbscan

    clusterer = hdbscan.HDBSCAN(
        min_cluster_size=max(2, cfg.semantic_min_cluster_size),
        min_samples=cfg.semantic_min_samples,
        cluster_selection_epsilon=cfg.semantic_cluster_selection_epsilon,
        metric="euclidean",
    )
    labels = clusterer.fit_predict(emb)
    return [int(x) for x in labels]


def _attach_noise_to_nearest(emb: np.ndarray, labels: list[int]) -> list[int]:
    labels = list(labels)
    noise_idx = [i for i, l in enumerate(labels) if l == -1]
    clustered = [i for i, l in enumerate(labels) if l != -1]
    if not clustered:
        return labels
    for i in noise_idx:
        # nearest clustered point by cosine distance
        sims = emb[clustered] @ emb[i]
        j = clustered[int(np.argmax(sims))]
        labels[i] = labels[j]
    return labels


def _chunk_id(article_id: str, strategy: str, seq: int) -> str:
    return f"{article_id}::{strategy}::{seq:05d}"


def get_chunking_service() -> ChunkingService:
    return ChunkingService()

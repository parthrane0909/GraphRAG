"""Phase 4: quantitative evaluation. Exact metric formulas; article-level gold; no fabrication."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from app.core.logging import get_logger

logger = get_logger(__name__)

# ---- gold mapping schema [DOC] ----
# {"question_id","gold_article_id","gold_chunk_ids":[],"reference_answer"}


# ---------- retrieval metrics (exact formulas) ----------

def recall_at_k(retrieved_ids: list[str], gold_ids: set[str], k: int) -> float:
    """Recall@k = |Retrieved_k ∩ Gold| / |Gold|."""
    if not gold_ids:
        return 0.0
    retrieved_k = retrieved_ids[:k]
    return len(set(retrieved_k) & gold_ids) / len(gold_ids)


def reciprocal_rank(retrieved_ids: list[str], gold_ids: set[str]) -> float:
    """RR = 1 / rank of first relevant result; 0 if none."""
    for i, cid in enumerate(retrieved_ids, 1):
        if cid in gold_ids:
            return 1.0 / i
    return 0.0


def mrr(all_retrieved: list[list[str]], all_gold: list[set[str]]) -> float:
    """MRR = (1/N) Σ RR_i."""
    n = len(all_retrieved)
    if n == 0:
        return 0.0
    return sum(reciprocal_rank(r, g) for r, g in zip(all_retrieved, all_gold)) / n


def recall_at_5(retrieved_ids: list[str], gold_ids: set[str]) -> float:
    return recall_at_k(retrieved_ids, gold_ids, 5)


def recall_at_10(retrieved_ids: list[str], gold_ids: set[str]) -> float:
    return recall_at_k(retrieved_ids, gold_ids, 10)


# ---------- generation metrics ----------

def rouge_l(prediction: str, reference: str) -> float:
    """ROUGE-L F1 via rouge_score."""
    from rouge_score import rouge_scorer

    scorer = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)
    return float(scorer.score(reference, prediction)["rougeL"].fmeasure)


def bert_score_batch(predictions: list[str], references: list[str], model_type: str | None = None) -> list[float]:
    """BERTScore F1 list. Uses bert_score; real model; no credentials."""
    if not predictions:
        return []
    from bert_score import score as _score

    _, _, f1 = _score(predictions, references, model_type=model_type, verbose=False, lang="en")
    return [float(x) for x in f1]


# ---------- per-question + aggregation ----------

@dataclass
class QuestionScore:
    question_id: str
    gold_article_id: str
    n_gold_chunks: int
    n_retrieved: int
    recall_at_5: float
    recall_at_10: float
    reciprocal_rank: float
    rouge_l: float
    bert_score: float | None = None
    retrieved_chunk_ids: list[str] = field(default_factory=list)
    gold_chunk_ids: list[str] = field(default_factory=list)
    generated_answer: str = ""
    reference_answer: str = ""
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def aggregate(scores: list[QuestionScore], retrieved_lists: list[list[str]], gold_lists: list[set[str]]) -> dict:
    n = len(scores)
    if n == 0:
        return {"n": 0}
    return {
        "n": n,
        "Recall@5": round(sum(s.recall_at_5 for s in scores) / n, 6),
        "Recall@10": round(sum(s.recall_at_10 for s in scores) / n, 6),
        "MRR": round(mrr(retrieved_lists, gold_lists), 6),
        "ROUGE-L": round(sum(s.rouge_l for s in scores) / n, 6),
        "BERTScore": round(sum(s.bert_score or 0.0 for s in scores) / n, 6) if any(s.bert_score is not None for s in scores) else None,
        "aggregation": "macro-average over questions; retrieval metrics vs article-level gold chunk set",
    }

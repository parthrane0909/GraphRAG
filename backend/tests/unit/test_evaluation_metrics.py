"""Phase 4 metrics: exact Recall@k, MRR, ROUGE-L, BERTScore integration, aggregation."""

from __future__ import annotations

from app.services.evaluation_service import (
    QuestionScore,
    aggregate,
    bert_score_batch,
    mrr,
    recall_at_10,
    recall_at_5,
    recall_at_k,
    reciprocal_rank,
    rouge_l,
)


def test_recall_at_k_exact() -> None:
    gold = {"a", "b", "c", "d"}
    retrieved = ["a", "x", "b", "y", "z"]
    assert recall_at_k(retrieved, gold, 5) == 2 / 4
    assert recall_at_5(retrieved, gold) == 0.5
    # @k uses only first k
    assert recall_at_k(["a", "x", "b"], gold, 1) == 1 / 4
    assert recall_at_10(retrieved, gold) == 0.5


def test_recall_empty_gold() -> None:
    assert recall_at_k(["a"], set(), 5) == 0.0


def test_recall_at_5_and_10_distinct() -> None:
    gold = {"g1", "g2"}
    retrieved = ["x"] * 5 + ["g1", "g2"] + ["y"] * 5  # gold at ranks 6,7
    assert recall_at_5(retrieved, gold) == 0.0
    assert recall_at_10(retrieved, gold) == 1.0


def test_reciprocal_rank() -> None:
    gold = {"g"}
    assert reciprocal_rank(["x", "g", "y"], gold) == 0.5
    assert reciprocal_rank(["g", "x"], gold) == 1.0
    assert reciprocal_rank(["x", "y"], gold) == 0.0


def test_mrr() -> None:
    all_ret = [["g", "x"], ["x", "g"], ["x", "y"]]
    all_gold = [{"g"}, {"g"}, {"g"}]
    # RRs: 1.0, 0.5, 0.0 -> mean 0.5
    assert mrr(all_ret, all_gold) == 0.5
    assert mrr([], []) == 0.0


def test_rouge_l() -> None:
    assert rouge_l("the cat sat on the mat", "the cat sat on the mat") == 1.0
    assert rouge_l("completely different words here", "the cat sat on the mat") < 0.3
    s = rouge_l("the cat sat", "the cat sat on the mat")
    assert 0.0 < s < 1.0


def test_bert_score_integration() -> None:
    preds = ["p53 is a tumor suppressor protein.", "aspirin reduces inflammation."]
    refs = ["p53 is a tumor suppressor protein.", "aspirin reduces inflammation."]
    out = bert_score_batch(preds, refs)
    assert len(out) == 2
    assert all(0.0 <= x <= 1.0 for x in out)
    assert out[0] > 0.9  # identical -> near 1
    assert bert_score_batch([], []) == []


def test_aggregate_macro() -> None:
    s1 = QuestionScore(question_id="q1", gold_article_id="A", n_gold_chunks=1, n_retrieved=10,
                       recall_at_5=1.0, recall_at_10=1.0, reciprocal_rank=1.0, rouge_l=1.0, bert_score=0.9)
    s2 = QuestionScore(question_id="q2", gold_article_id="B", n_gold_chunks=1, n_retrieved=10,
                       recall_at_5=0.0, recall_at_10=1.0, reciprocal_rank=0.5, rouge_l=0.5, bert_score=0.8)
    agg = aggregate([s1, s2], [["A", "x"], ["x", "B"]], [{"A"}, {"B"}])
    assert agg["n"] == 2
    assert agg["Recall@5"] == 0.5
    assert agg["Recall@10"] == 1.0
    assert agg["MRR"] == 0.75
    assert agg["ROUGE-L"] == 0.75
    assert agg["BERTScore"] == 0.85

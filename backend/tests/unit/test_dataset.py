"""Dataset: normalization, stable ids, PubMedQA context parsing, matching filter, metadata."""

from __future__ import annotations

from app.services.dataset_service import (
    _build_qa_index,
    _filter_matching_qa,
    _parse_pubmedqa_context,
    normalize_text,
    stable_article_id,
)

PQA = [
    {"pubid": "21645374", "question": "Do mitochondria...?",
     "context": "{'contexts': ['Programmed cell death.', 'Mitochondria dynamics.'], 'labels': ['BACKGROUND'], 'meshes': []}",
     "long_answer": "Results depicted mitochondrial dynamics.", "final_decision": "yes"},
    {"pubid": "99999999", "question": "Unrelated?",
     "context": {"contexts": ["Some other abstract."], "labels": [], "meshes": []},
     "long_answer": "x", "final_decision": "no"},
]


def test_normalize_text() -> None:
    assert normalize_text("  Background:\nThe  study... ") == "background the study"
    assert normalize_text("P53 (TP53)!") == "p53 tp53"


def test_stable_article_id_deterministic_not_fabricated() -> None:
    a = stable_article_id("some abstract text")
    b = stable_article_id("some abstract text")
    assert a == b and a.startswith("pubmed-") and len(a) == len("pubmed-") + 16
    assert stable_article_id("a") != stable_article_id("b")


def test_parse_pubmedqa_context() -> None:
    assert _parse_pubmedqa_context("{'contexts': ['A','B']}") == ["A", "B"]
    assert _parse_pubmedqa_context({"contexts": ["C"]}) == ["C"]
    assert _parse_pubmedqa_context('{"contexts": ["D"]}') == ["D"]
    assert _parse_pubmedqa_context("garbage") == []
    assert _parse_pubmedqa_context(None) == []


def test_qa_index_builds_key() -> None:
    idx = _build_qa_index(PQA, "qiaojin/PubMedQA")
    assert idx.key_to_pmid  # key from context
    assert "21645374" in idx.key_to_pmid.values()


def test_matching_filter_only_matching_pubids() -> None:
    idx = _build_qa_index(PQA, "qiaojin/PubMedQA")
    selected = {"21645374"}  # only this article in selected 5000
    matching = _filter_matching_qa(PQA, idx, selected, "qiaojin/PubMedQA")
    assert len(matching) == 1
    m = matching[0]
    assert m.gold_article_id == "21645374"
    assert m.reference_answer == "Results depicted mitochondrial dynamics."  # long answer
    assert m.final_decision == "yes"
    assert m.question == "Do mitochondria...?"
    # gold schema fields present
    d = m.__dict__
    assert {"question_id", "gold_article_id", "gold_chunk_ids", "reference_answer"}.issubset(d.keys())
    # not silently expanded: only matching kept
    assert all(x.gold_article_id in selected for x in matching)


def test_matching_empty_when_no_overlap() -> None:
    idx = _build_qa_index(PQA, "qiaojin/PubMedQA")
    assert _filter_matching_qa(PQA, idx, {"NOTPRESENT"}, "qiaojin/PubMedQA") == []


def test_missing_metadata_not_fabricated() -> None:
    from app.models.article import Article
    a = Article(article_id="pubmed-x", abstract="text")
    assert a.title is None and a.pub_date is None and a.pmid is None

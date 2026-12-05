"""Phase 1 chunking: exactness, boundaries, noise, ordering, JSONL contract."""

from __future__ import annotations

import json

from app.models.article import Article
from app.services.chunking_service import (
    FIXED_TOKEN,
    SEMANTIC,
    SENTENCE,
    ChunkingConfig,
    ChunkingService,
)
from app.services.preprocessing_service import SentenceSplitter, normalize_whitespace

ABSTRACT = (
    "p53 is a tumor suppressor protein. It regulates cell cycle arrest in response to DNA damage. "
    "TP53 mutations occur frequently in human cancers. Loss of p53 function promotes genomic instability. "
    "Restoring p53 activity can induce apoptosis in tumor cells. Many therapeutic strategies target the p53 pathway."
)


def article(text: str = ABSTRACT, aid: str = "PMID123") -> Article:
    return Article(article_id=aid, abstract=text)


def test_normalize_whitespace() -> None:
    assert normalize_whitespace("a\n\nb   c\t d") == "a b c d"
    assert normalize_whitespace("") == ""


def test_sentence_splitter_order_and_nonempty() -> None:
    sp = SentenceSplitter()
    sents = sp.split(ABSTRACT)
    assert len(sents) >= 4
    assert all(s.strip() for s in sents)
    assert sents[0].startswith("p53")
    # order preserved
    joined = " ".join(sents)
    assert joined.index("p53") < joined.index("TP53") < joined.index("apoptosis")


def test_fixed_token_exact_100_no_overlap() -> None:
    svc = ChunkingService()
    long_text = "the " * 350
    chunks = svc.chunk_article(article(long_text), FIXED_TOKEN, ChunkingConfig(fixed_chunk_tokens=100, fixed_chunk_overlap=0))
    assert len(chunks) == 4  # ceil(350/100)
    tok = svc.tokenizer
    first_len = len(tok.encode(chunks[0].text, add_special_tokens=False))
    assert first_len == 100
    # no overlap: token streams concatenate exactly
    recon = tok.encode(chunks[0].text, add_special_tokens=False) + tok.encode(chunks[1].text, add_special_tokens=False)
    assert len(recon) == 200
    assert chunks[0].chunk_id.endswith("::00000")
    assert all(c.strategy == FIXED_TOKEN for c in chunks)


def test_fixed_token_baseline_defaults() -> None:
    svc = ChunkingService()
    cfg = svc.config_from_settings()
    assert cfg.fixed_chunk_tokens == 100
    assert cfg.fixed_chunk_overlap == 0


def test_fixed_token_preserves_final_incomplete() -> None:
    svc = ChunkingService()
    text = "the " * 150
    chunks = svc.chunk_article(article(text), FIXED_TOKEN, ChunkingConfig())
    assert len(chunks) == 2
    last = svc.tokenizer.encode(chunks[-1].text, add_special_tokens=False)
    assert len(last) == 50  # incomplete tail preserved


def test_sentence_boundary_intact_and_order() -> None:
    svc = ChunkingService()
    chunks = svc.chunk_article(article(), SENTENCE, ChunkingConfig(sentence_chunk_token_limit=20))
    assert chunks
    # sentence boundaries intact: no chunk starts mid-sentence; ordering preserved
    all_idx = [i for c in chunks for i in c.sentence_indices]
    assert all_idx == sorted(all_idx)
    for c in chunks:
        assert c.sentence_indices == sorted(c.sentence_indices)
    assert chunks[-1].sentence_end == len(svc._splitter.split(ABSTRACT)) - 1
    # final incomplete chunk preserved
    assert chunks[-1].text.strip().endswith(".")


def test_sentence_limit_not_forced_to_100() -> None:
    svc = ChunkingService()
    cfg = svc.config_from_settings()
    assert cfg.sentence_chunk_token_limit != 100 or cfg.sentence_chunk_token_limit == 256


def test_semantic_preserves_all_sentences_no_drop() -> None:
    svc = ChunkingService()
    chunks = svc.chunk_article(article(), SEMANTIC, ChunkingConfig(semantic_min_cluster_size=2))
    n_sents = len(svc._splitter.split(ABSTRACT))
    covered = sorted(i for c in chunks for i in c.sentence_indices)
    assert covered == list(range(n_sents))  # noise retained, nothing silently discarded
    assert all(c.strategy == SEMANTIC for c in chunks)
    # original order inside each cluster
    for c in chunks:
        assert c.sentence_indices == sorted(c.sentence_indices)
    assert all(c.article_id == "PMID123" for c in chunks)


def test_semantic_agglomerative_alternative() -> None:
    svc = ChunkingService()
    chunks = svc.chunk_article(article(), SEMANTIC, ChunkingConfig(semantic_clusterer="agglomerative", semantic_n_clusters=2))
    assert chunks
    covered = sorted(i for c in chunks for i in c.sentence_indices)
    n_sents = len(svc._splitter.split(ABSTRACT))
    assert covered == list(range(n_sents))


def test_semantic_params_recorded() -> None:
    svc = ChunkingService()
    cfg = ChunkingConfig(semantic_min_cluster_size=3, semantic_clusterer="hdbscan")
    assert cfg.semantic_min_cluster_size == 3
    assert cfg.semantic_clusterer == "hdbscan"


def test_chunk_jsonl_contract(tmp_path) -> None:
    svc = ChunkingService()
    chunks = svc.chunk_article(article(), FIXED_TOKEN, ChunkingConfig())
    out = tmp_path / "fixed_token.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c.required()) + "\n")
    for line in out.read_text(encoding="utf-8").splitlines():
        obj = json.loads(line)
        assert set(["article_id", "chunk_id", "text", "strategy"]).issubset(obj.keys())
        assert isinstance(obj["text"], str) and obj["text"]

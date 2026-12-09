"""Retrieval: vector, depth-2 expansion, dedup, fusion, contract, failure handling (mocked repo)."""

from __future__ import annotations

import numpy as np

from app.models.retrieval import GraphExpansionStatus
from app.services.retrieval_service import RetrievalService, _normalize_similarity
from app.services.reranking_service import apply_centrality, fuse_score, graph_relevance

DIM = 384


def vec(seed: float) -> list[float]:
    rng = np.random.RandomState(int(seed * 1000) % (2**31))
    return rng.rand(DIM).tolist()


class FakeRepo:
    """Simulates a small chunk graph."""

    def __init__(self, rows, hop1=None, hop2=None, fail_hop1=False) -> None:
        self.rows = rows
        self.hop1 = hop1 or []
        self.hop2 = hop2 or []
        self.fail_hop1 = fail_hop1
        self.queries: list[tuple[str, dict]] = []

    def run(self, query, parameters=None, *, database=None):
        self.queries.append((query, parameters or {}))
        p = parameters or {}
        if "queryNodes" in query:
            return self.rows
        if query.strip().startswith("MATCH (seed:Chunk)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(other:Chunk)\nWHERE seed.chunk_id IN $seed_ids AND other.chunk_id <> seed.chunk_id"):
            if self.fail_hop1:
                raise RuntimeError("boom: graph expansion error")
            return self.hop1
        if "$exclude" in query:
            return self.hop2
        return []

    def close(self):
        pass


def _seed_rows():
    return [
        {"chunk_id": "c1", "article_id": "A1", "text": "p53 tumor suppressor", "embedding": vec(1.0), "vector_score": 0.9},
        {"chunk_id": "c2", "article_id": "A2", "text": "DNA damage response", "embedding": vec(2.0), "vector_score": 0.8},
    ]


def test_retrieve_signature_defaults_and_contract(monkeypatch) -> None:
    # stub embedding
    import app.services.retrieval_service as rs
    monkeypatch.setattr(rs.embedding_service, "embed_one", lambda q: vec(1.0))
    repo = FakeRepo(rows=_seed_rows())
    svc = RetrievalService(repo=repo)
    r = svc.retrieve("p53?", top_k=5, expand_graph=True)
    assert r.query == "p53?" and r.top_k == 5 and r.expand_graph is True
    assert r.alpha == 0.7 and r.beta == 0.3
    assert len(r.initial_vector_results) == 2
    assert r.graph_expansion_status in (GraphExpansionStatus.SUCCESS, GraphExpansionStatus.EMPTY)
    assert set(["chunk_id", "article_id", "similarity_score", "graph_relevance", "score"]).issubset(
        r.final_ranked_chunks[0].model_dump().keys())
    assert r.source_article_ids == sorted(r.source_article_ids)
    assert r.chunk_ids == [c.chunk_id for c in r.final_ranked_chunks]


def test_default_top_k_5() -> None:
    import inspect
    sig = inspect.signature(RetrievalService.retrieve)
    assert sig.parameters["top_k"].default == 5
    assert sig.parameters["expand_graph"].default is True


def test_depth2_expansion_and_dedup_cycles(monkeypatch) -> None:
    import app.services.retrieval_service as rs
    monkeypatch.setattr(rs.embedding_service, "embed_one", lambda q: vec(1.0))
    repo = FakeRepo(
        rows=_seed_rows(),
        hop1=[{"chunk_id": "c3", "article_id": "A3", "text": "x", "embedding": vec(3.0)},
              {"chunk_id": "c1", "article_id": "A1", "text": "p53 tumor suppressor", "embedding": vec(1.0)}],  # cycle back to seed
        hop2=[{"chunk_id": "c4", "article_id": "A4", "text": "y", "embedding": vec(4.0)},
              {"chunk_id": "c3", "article_id": "A3", "text": "x", "embedding": vec(3.0)}],  # dup hop1
    )
    svc = RetrievalService(repo=repo)
    r = svc.retrieve("q", top_k=5, expand_graph=True)
    ids = [c.chunk_id for c in r.final_ranked_chunks]
    assert len(ids) == len(set(ids))           # dedup by stable chunk_id
    assert "c1" in ids and ids.count("c1") == 1  # cycle handled
    assert "c3" in ids and ids.count("c3") == 1  # dup handled
    assert "c4" in ids                            # depth-2 reached
    d = {c.chunk_id: c.graph_distance for c in r.final_ranked_chunks}
    assert d["c1"] == 0 and d["c3"] == 1 and d["c4"] == 2
    # hop2 query received exclude list
    hop2_calls = [q for q, p in repo.queries if "$exclude" in q]
    assert hop2_calls
    # hop1 query uses preserved documented pattern
    assert any("(:Chunk)-[:MENTIONS]->(:Entity)<-[:MENTIONS]-(:Chunk)" in q or
               "MATCH (seed:Chunk)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(other:Chunk)" in q
               for q, _ in repo.queries)


def test_graph_expansion_failure_preserves_vector(monkeypatch) -> None:
    import app.services.retrieval_service as rs
    monkeypatch.setattr(rs.embedding_service, "embed_one", lambda q: vec(1.0))
    repo = FakeRepo(rows=_seed_rows(), fail_hop1=True)
    svc = RetrievalService(repo=repo)
    r = svc.retrieve("q", top_k=5, expand_graph=True)
    assert r.graph_expansion_status == GraphExpansionStatus.FAILED
    assert r.graph_expansion_error
    # vector results preserved, not silently presented as successful graph-enhanced
    assert {c.chunk_id for c in r.final_ranked_chunks} == {"c1", "c2"}
    assert r.graph_expanded_results == []


def test_expand_graph_disabled(monkeypatch) -> None:
    import app.services.retrieval_service as rs
    monkeypatch.setattr(rs.embedding_service, "embed_one", lambda q: vec(1.0))
    repo = FakeRepo(rows=_seed_rows(), hop1=[{"chunk_id": "c3", "article_id": "A3", "text": "x", "embedding": vec(3.0)}])
    svc = RetrievalService(repo=repo)
    r = svc.retrieve("q", top_k=5, expand_graph=False)
    assert r.graph_expansion_status == GraphExpansionStatus.DISABLED
    assert not r.graph_expanded_results
    assert len(r.final_ranked_chunks) <= 5
    assert not any("$exclude" in q for q, _ in repo.queries)  # no expansion queries


def test_fusion_math() -> None:
    assert fuse_score(1.0, 1.0, 0.7, 0.3) == 1.0
    assert abs(fuse_score(1.0, 0.0, 0.7, 0.3) - 0.7) < 1e-9
    assert abs(fuse_score(0.0, 1.0, 0.7, 0.3) - 0.3) < 1e-9
    assert graph_relevance(0) == 1.0 and abs(graph_relevance(1) - 0.5) < 1e-9 and abs(graph_relevance(2) - 1/3) < 1e-9
    assert _normalize_similarity(1.0) == 1.0 and _normalize_similarity(-1.0) == 0.0 and _normalize_similarity(0.0) == 0.5
    try:
        fuse_score(1, 1, 0.5, 0.6)
        assert False
    except ValueError:
        pass


def test_centrality_fusion_lambda() -> None:
    from app.models.retrieval import RetrievedChunk
    chunks = [RetrievedChunk(chunk_id="a", article_id="A", text="", similarity_score=0.9, graph_relevance=1.0, score=0.9),
              RetrievedChunk(chunk_id="b", article_id="B", text="", similarity_score=0.5, graph_relevance=1.0, score=0.5)]
    out = apply_centrality(chunks, {"a": 0.0, "b": 10.0}, lam=0.7)
    b = next(c for c in out if c.chunk_id == "b")
    assert abs(b.centrality - 1.0) < 1e-9
    assert abs(b.final_score - (0.7 * 0.5 + 0.3 * 1.0)) < 1e-9


def test_hop2_distincts_chunks_before_optional_article_expansion() -> None:
    """Query-plan optimization preserves outputs; never truncates hop1/hop2 or changes scoring."""
    from app.services.retrieval_service import HOP2_QUERY

    query = HOP2_QUERY.strip()
    distinct_pos = query.index("WITH DISTINCT other")
    optional_pos = query.index("OPTIONAL MATCH (other_article:Article)-[:HAS_CHUNK]->(other)")
    assert distinct_pos < optional_pos
    assert query.index("RETURN other.chunk_id") > optional_pos
    assert "RETURN DISTINCT" not in query
    for preserved in (
        "seed.chunk_id IN $seed_ids",
        "NOT other.chunk_id IN $exclude",
        "other.chunk_id <> seed.chunk_id",
        "other.embedding",
        "other_article.title",
        "other_article.pub_date",
        "HAS_CHUNK",
        "MENTIONS",
    ):
        assert preserved in query
    assert "LIMIT" not in query

"""Phase 2 graph schema + similarity threshold + idempotent batching (mocked Neo4j)."""

from __future__ import annotations

import numpy as np

from app.services.graph_service import (
    CONSTRAINTS,
    MERGE_ARTICLE,
    MERGE_CHUNK,
    MERGE_MENTION,
    MERGE_SEMANTIC_SIMILAR,
    GraphService,
    _as_float_list,
    vector_index_ddl,
)


class FakeRepo:
    def __init__(self) -> None:
        self.writes: list[tuple[str, dict]] = []
        self.batched: list[tuple[str, list, int | None]] = []

    def run_write(self, query, parameters=None):
        self.writes.append((query, parameters or {}))

    def batched_write(self, query, rows, *, batch_size=None, key="rows", on_batch=None):
        rows = list(rows)
        self.batched.append((query, rows, batch_size))
        return len(rows)

    def scalar(self, query, parameters=None, field=None):
        return 0

    def run(self, query, parameters=None, *, database=None):
        return []


def _unit_chunk(cid: str, vec: list[float], article="A") -> dict:
    return {"chunk_id": cid, "text": cid, "article_id": article, "embedding": vec}


def test_vector_index_ddl_correct_neo4j526() -> None:
    ddl = vector_index_ddl("chunk_embedding_index", 384)
    assert "CREATE VECTOR INDEX chunk_embedding_index IF NOT EXISTS" in ddl
    assert "FOR (c:Chunk) ON (c.embedding)" in ddl
    assert "`vector.dimensions`: 384" in ddl
    assert "`vector.similarity_function`: 'cosine'" in ddl


def test_constraints_unique() -> None:
    joined = " ".join(CONSTRAINTS)
    assert "Article" in joined and "article_id IS UNIQUE" in joined
    assert "Chunk" in joined and "chunk_id IS UNIQUE" in joined
    assert "Entity" in joined and "(e.name, e.type) IS UNIQUE" in joined


def test_merge_cypher_uses_unwind_and_merge() -> None:
    for q in (MERGE_ARTICLE, MERGE_CHUNK, MERGE_MENTION, MERGE_SEMANTIC_SIMILAR):
        assert "UNWIND $rows" in q
        assert "MERGE" in q
    assert ":HAS_CHUNK" in MERGE_CHUNK
    assert ":MENTIONS" in MERGE_MENTION
    assert ":SEMANTIC_SIMILAR" in MERGE_SEMANTIC_SIMILAR


def test_semantic_threshold_strictly_greater_085() -> None:
    repo = FakeRepo()
    g = GraphService(repo=repo)
    dim = 384
    # craft vectors: identical pair (sim=1), orthogonal pair, and a pair at exactly 0.85 should NOT pass
    a = [1.0] + [0.0] * (dim - 1)
    b = [1.0] + [0.0] * (dim - 1)
    c = [0.0, 1.0] + [0.0] * (dim - 2)
    # d constructed to have cosine exactly 0.85 with a:
    import math
    d = [0.85, math.sqrt(1 - 0.85**2)] + [0.0] * (dim - 2)
    chunks = [
        _unit_chunk("a", a), _unit_chunk("b", b), _unit_chunk("c", c), _unit_chunk("d", d),
    ]
    g.create_semantic_similarities(chunks, threshold=0.85)
    sem = [b for (q, b, _) in repo.batched if q == MERGE_SEMANTIC_SIMILAR]
    pairs = sem[0] if sem else []
    keys = {(p["a"], p["b"]) for p in pairs}
    assert ("a", "b") in keys          # sim == 1.0 > 0.85
    assert ("a", "d") not in keys       # sim == 0.85 exactly -> NOT strictly greater
    assert ("a", "c") not in keys       # orthogonal
    # scores recorded
    for p in pairs:
        assert p["score"] > 0.85


def test_as_float_list_validates_dim() -> None:
    assert len(_as_float_list([0.0] * 384)) == 384
    try:
        _as_float_list([0.0] * 10)
        assert False, "should raise"
    except ValueError:
        pass
    # string json
    assert len(_as_float_list("[" + ",".join(["0"] * 384) + "]")) == 384


def test_batched_ingestion_configurable() -> None:
    repo = FakeRepo()
    g = GraphService(repo=repo)
    rows = [_unit_chunk(f"c{i}", [0.1] * 384) for i in range(5)]
    n = g.ingest_chunks(rows, batch_size=2)
    assert n == 5
    q, passed_rows, bs = repo.batched[0]
    assert q == MERGE_CHUNK and bs == 2

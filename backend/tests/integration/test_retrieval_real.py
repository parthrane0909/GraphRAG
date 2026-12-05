"""Integration: real Neo4j retrieval + depth-2 expansion + contract. Skipped if unavailable."""

from __future__ import annotations

import pytest

from app.repositories.neo4j_repository import Neo4jRepository
from app.services.retrieval_service import RetrievalService


def _neo4j_available() -> bool:
    try:
        r = Neo4jRepository(); ok = r.verify_connectivity(); r.close(); return ok
    except Exception:
        return False


@pytest.mark.skipif(not _neo4j_available(), reason="Neo4j not available")
def test_real_retrieval_contract_and_depth() -> None:
    repo = Neo4jRepository()
    svc = RetrievalService(repo=repo)
    # only meaningful if graph has chunks
    n = repo.scalar("MATCH (c:Chunk) RETURN count(c) AS c")
    if not n:
        pytest.skip("empty graph")
    r = svc.retrieve("cancer p53 tumor suppressor", top_k=5, expand_graph=True)
    assert r.top_k == 5 and r.expand_graph
    assert len(r.initial_vector_results) == 5
    assert r.alpha == 0.7 and r.beta == 0.3
    assert len(r.final_ranked_chunks) >= 5
    assert len({c.chunk_id for c in r.final_ranked_chunks}) == len(r.final_ranked_chunks)
    # graph distances respect max depth 2
    for c in r.final_ranked_chunks:
        assert c.graph_distance is None or c.graph_distance in (0, 1, 2)
    # expansion status reported honestly
    assert r.graph_expansion_status.value in ("SUCCESS", "EMPTY", "FAILED")
    repo.close()

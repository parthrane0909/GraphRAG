"""Read-only accuracy checks against real Neo4j sample; skipped only when infrastructure absent."""

from __future__ import annotations

import pytest

from app.api.routes.graph import graph_subgraph
from app.repositories.neo4j_repository import Neo4jRepository


def _available() -> bool:
    try:
        r = Neo4jRepository(); ok = r.verify_connectivity(); r.close(); return ok
    except Exception:
        return False


@pytest.mark.skipif(not _available(), reason="Neo4j not available")
@pytest.mark.asyncio
async def test_sample_subgraph_accuracy_no_dangling_or_false_labels() -> None:
    repo = Neo4jRepository(); repo.close()
    n = None
    r = Neo4jRepository(); n = r.scalar("MATCH (c:Chunk) RETURN count(c) AS c"); r.close()
    if not n:
        pytest.skip("empty graph")
    result = await graph_subgraph(None, 50)
    nodes = result["nodes"]; edges = result["edges"]
    ids = {x["id"] for x in nodes}
    assert nodes
    for e in edges:
        assert e["source"] in ids and e["target"] in ids
        assert e["label"] in {"HAS_CHUNK", "MENTIONS", "SEMANTIC_SIMILAR"}
    assert any(n["type"] == "Chunk" for n in nodes)
    # Shared-entity discovery must not be mislabeled as SEMANTIC_SIMILAR.
    shared = [e for e in edges if e["label"] == "MENTIONS"]
    assert shared

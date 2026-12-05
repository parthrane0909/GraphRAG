"""Graph API."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.services.graph_service import GraphService

router = APIRouter()


@router.get("/graph/stats")
async def graph_stats() -> dict[str, object]:
    g = GraphService()
    try:
        return {"stats": g.stats(), "embeddings": g.validate_embeddings(), "vector_index": g.vector_index_status()}
    finally:
        g.repo.close()


@router.get("/graph/subgraph")
async def graph_subgraph(
    chunk_id: str = Query(..., min_length=1),
    limit: int = Query(50, ge=1, le=500),
) -> dict[str, object]:
    """Retrieve a small subgraph around a chunk for visualization."""
    g = GraphService()
    try:
        rows = g.repo.run(
            """
            MATCH (c:Chunk {chunk_id: $cid})
            OPTIONAL MATCH (c)-[:MENTIONS]->(e:Entity)
            OPTIONAL MATCH (e)<-[:MENTIONS]-(other:Chunk)
            WITH c, e, other LIMIT $limit
            RETURN c.chunk_id AS chunk, c.article_id AS article, collect(DISTINCT e.name) AS entities,
                   collect(DISTINCT other.chunk_id) AS related
            """,
            {"cid": chunk_id, "limit": limit},
        )
        return {"chunk_id": chunk_id, "subgraph": rows}
    finally:
        g.repo.close()

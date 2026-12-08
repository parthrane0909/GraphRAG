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


def _short(label: str, max_len: int = 30) -> str:
    if len(label) <= max_len:
        return label
    tail = label.split("::")[-1]
    return tail if len(tail) <= max_len else label[: max_len - 1] + "…"


def _sample_chunk_id(g: GraphService) -> str | None:
    """Pick a real connected Chunk; fall back to any real Chunk; never fabricate."""
    connected = g.repo.run(
        """
        MATCH (c:Chunk)-[:MENTIONS]->(:Entity)
        WITH c, count(*) AS degree
        ORDER BY degree DESC, c.chunk_id ASC
        LIMIT 1
        RETURN c.chunk_id AS chunk_id
        """
    )
    if connected:
        return str(connected[0]["chunk_id"])
    any_chunk = g.repo.run("MATCH (c:Chunk) RETURN c.chunk_id AS chunk_id ORDER BY c.chunk_id LIMIT 1")
    return str(any_chunk[0]["chunk_id"]) if any_chunk else None


def _subgraph_for_chunk(g: GraphService, chunk_id: str, limit: int) -> dict[str, object]:
    chunk_rows = g.repo.run(
        """
        MATCH (c:Chunk {chunk_id: $cid})
        RETURN c.chunk_id AS chunk_id, c.text AS text,
               coalesce(c.article_id, '') AS article_id, c.embedding IS NOT NULL AS has_embedding
        """,
        {"cid": chunk_id},
    )
    if not chunk_rows:
        return {"chunk_id": chunk_id, "nodes": [], "edges": [], "subgraph": [], "message": "Chunk not found"}

    chunk = chunk_rows[0]
    cid = str(chunk["chunk_id"])
    nodes: list[dict[str, object]] = []
    edges: list[dict[str, object]] = []
    node_ids: set[str] = set()
    edge_ids: set[str] = set()

    def add_node(node_id: str, label: str, node_type: str, **extra: object) -> None:
        if node_id in node_ids:
            return
        node_ids.add(node_id)
        nodes.append({"id": node_id, "label": _short(label or node_id), "type": node_type, **extra})

    def add_edge(source: str, target: str, label: str, **extra: object) -> None:
        edge_id = f"{source}->{target}:{label}:{extra.get('name', '')}"
        if edge_id in edge_ids or source == target:
            return
        edge_ids.add(edge_id)
        edges.append({"id": edge_id, "source": source, "target": target, "label": label, **extra})

    add_node(cid, cid, "Chunk", chunk_id=cid, text=chunk.get("text") or "", article_id=chunk.get("article_id") or "")

    article_rows = g.repo.run(
        """
        MATCH (a:Article)-[:HAS_CHUNK]->(c:Chunk {chunk_id: $cid})
        RETURN a.article_id AS article_id, a.title AS title, a.pub_date AS pub_date
        LIMIT 1
        """,
        {"cid": cid},
    )
    article_id = str(chunk.get("article_id") or (article_rows[0].get("article_id") if article_rows else "") or "")
    article_title = article_rows[0].get("title") if article_rows else None
    article_pub_date = article_rows[0].get("pub_date") if article_rows else None
    if article_id:
        add_node(article_id, str(article_title or article_id), "Article", article_id=article_id,
                 title=article_title, pub_date=article_pub_date)
        add_edge(article_id, cid, "HAS_CHUNK")

    entity_rows = g.repo.run(
        """
        MATCH (c:Chunk {chunk_id: $cid})-[:MENTIONS]->(e:Entity)
        RETURN DISTINCT e.name AS name, e.type AS type ORDER BY name LIMIT $limit
        """,
        {"cid": cid, "limit": limit},
    )
    entity_names: list[str] = []
    for row in entity_rows:
        name = str(row.get("name") or "")
        etype = str(row.get("type") or "ENTITY")
        if not name:
            continue
        entity_names.append(name)
        entity_id = f"entity::{name}::{etype}"
        add_node(entity_id, name, "Entity", name=name, entity_type=etype)
        add_edge(cid, entity_id, "MENTIONS", name=name, entity_type=etype)

    related_rows = g.repo.run(
        """
        MATCH (c:Chunk {chunk_id: $cid})-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(other:Chunk)
        WHERE other.chunk_id <> $cid
        RETURN DISTINCT e.name AS entity_name, e.type AS entity_type,
               other.chunk_id AS other_chunk_id, other.text AS other_text,
               coalesce(other.article_id, '') AS other_article_id
        ORDER BY entity_name, other_chunk_id LIMIT $limit
        """,
        {"cid": cid, "limit": limit},
    )
    related_chunks: list[str] = []
    for row in related_rows:
        name = str(row.get("entity_name") or "")
        etype = str(row.get("entity_type") or "ENTITY")
        other_id = str(row.get("other_chunk_id") or "")
        if not name or not other_id:
            continue
        related_chunks.append(other_id)
        entity_id = f"entity::{name}::{etype}"
        add_node(entity_id, name, "Entity", name=name, entity_type=etype)
        add_edge(cid, entity_id, "MENTIONS", name=name, entity_type=etype)
        add_node(other_id, other_id, "Chunk", chunk_id=other_id, text=row.get("other_text") or "",
                 article_id=row.get("other_article_id") or "")
        add_edge(other_id, entity_id, "MENTIONS", name=name, entity_type=etype, expansion=True)
        if len(edges) >= limit * 3:
            break

    similar_rows = g.repo.run(
        """
        MATCH (c:Chunk {chunk_id: $cid})-[r:SEMANTIC_SIMILAR]-(other:Chunk)
        WHERE other.chunk_id <> $cid
        RETURN DISTINCT other.chunk_id AS other_chunk_id, other.text AS other_text,
               coalesce(other.article_id, '') AS other_article_id, r.score AS score
        ORDER BY score DESC LIMIT $limit
        """,
        {"cid": cid, "limit": max(3, limit // 3)},
    )
    similar_chunks: list[str] = []
    for row in similar_rows:
        other_id = str(row.get("other_chunk_id") or "")
        if not other_id:
            continue
        similar_chunks.append(other_id)
        add_node(other_id, other_id, "Chunk", chunk_id=other_id, text=row.get("other_text") or "",
                 article_id=row.get("other_article_id") or "")
        add_edge(cid, other_id, "SEMANTIC_SIMILAR", score=row.get("score"))

    subgraph = [{
        "chunk": cid,
        "article": article_id,
        "entities": entity_names,
        "related": sorted(set(related_chunks)),
        "semantic_similar": sorted(set(similar_chunks)),
        "nodes": nodes,
        "edges": edges,
    }]
    return {
        "chunk_id": cid,
        "nodes": nodes,
        "edges": edges,
        "subgraph": subgraph,
        "message": None,
    }


@router.get("/graph/chunks")
async def graph_chunks(
    query: str = Query("", max_length=200),
    limit: int = Query(20, ge=1, le=100),
) -> dict[str, object]:
    """Return real Chunk IDs for search/select. Bounded; no fabricated suggestions."""
    g = GraphService()
    try:
        q = query.strip()
        if q:
            rows = g.repo.run(
                """
                MATCH (c:Chunk)
                OPTIONAL MATCH (a:Article)-[:HAS_CHUNK]->(c)
                WHERE toLower(c.chunk_id) CONTAINS toLower($q)
                   OR toLower(c.text) CONTAINS toLower($q)
                   OR toLower(coalesce(c.article_id, '')) CONTAINS toLower($q)
                   OR toLower(coalesce(a.title, '')) CONTAINS toLower($q)
                RETURN c.chunk_id AS chunk_id, coalesce(c.article_id, a.article_id, '') AS article_id,
                       left(c.text, 240) AS preview, a.title AS article_title
                ORDER BY c.chunk_id LIMIT $limit
                """,
                {"q": q, "limit": limit},
            )
        else:
            sample = _sample_chunk_id(g)
            rows = []
            if sample:
                rows = g.repo.run(
                    """
                    MATCH (c:Chunk {chunk_id: $cid})
                    OPTIONAL MATCH (a:Article)-[:HAS_CHUNK]->(c)
                    RETURN c.chunk_id AS chunk_id, coalesce(c.article_id, a.article_id, '') AS article_id,
                           left(c.text, 240) AS preview, a.title AS article_title
                    """,
                    {"cid": sample},
                )
        return {"items": rows, "total_returned": len(rows)}
    finally:
        g.repo.close()


@router.get("/graph/subgraph")
async def graph_subgraph(
    chunk_id: str | None = Query(None, max_length=500),
    limit: int = Query(50, ge=1, le=500),
) -> dict[str, object]:
    """Return a bounded accurate subgraph. With no chunk_id, show a real connected sample."""
    g = GraphService()
    try:
        cid = (chunk_id or "").strip() or _sample_chunk_id(g)
        if not cid:
            return {"chunk_id": None, "nodes": [], "edges": [], "subgraph": [],
                    "message": "No Chunk nodes are available in Neo4j."}
        # A user-supplied invalid ID returns an explicit empty state, never synthetic data.
        result = _subgraph_for_chunk(g, cid, limit)
        return result
    finally:
        g.repo.close()

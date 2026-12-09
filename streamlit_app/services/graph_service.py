"""Streamlit knowledge-graph adapter. Reuses real Neo4j + existing accurate subgraph query."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.api.routes.graph import _sample_chunk_id, _subgraph_for_chunk
from app.repositories.neo4j_repository import Neo4jRepository
from app.services.graph_service import GraphService


@st.cache_resource(show_spinner=False)
def get_repo() -> Neo4jRepository:
    """Shared driver for read-only Streamlit graph operations; never closed per query."""
    return Neo4jRepository()


def _with_repo(fn):
    return fn(get_repo())


@st.cache_data(ttl=20, show_spinner=False)
def graph_stats() -> dict[str, Any]:
    """Short-TTL real DB reads; explicit refresh invalidates. No graph results cached indefinitely."""

    def read(repo: Neo4jRepository):
        g = GraphService(repo=repo)
        return {
            "stats": g.stats(),
            "embeddings": g.validate_embeddings(),
            "vector_index": g.vector_index_status(),
        }

    return _with_repo(read)


def sample_chunk_id() -> str | None:
    def read(repo: Neo4jRepository):
        g = GraphService(repo=repo)
        return _sample_chunk_id(g)

    return _with_repo(read)


def subgraph(chunk_id: str | None = None, *, limit: int = 50) -> dict[str, Any]:
    def read(repo: Neo4jRepository):
        g = GraphService(repo=repo)
        cid = (chunk_id or "").strip() or _sample_chunk_id(g)
        if not cid:
            return {
                "chunk_id": None,
                "nodes": [],
                "edges": [],
                "subgraph": [],
                "message": "No Chunk nodes are available in Neo4j.",
            }
        return _subgraph_for_chunk(g, cid, max(1, min(limit, 500)))

    return _with_repo(read)


def search_chunks(
    query: str = "",
    *,
    limit: int = 20,
    article_id: str | None = None,
    search_type: str = "all",
) -> list[dict[str, Any]]:
    """Bounded real chunk search; concept/article/chunk modes search actual Neo4j fields."""

    def read(repo: Neo4jRepository) -> list[dict[str, Any]]:
        q = query.strip()
        article = (article_id or "").strip()
        mode = (search_type or "all").strip().lower()
        conditions = []
        params: dict[str, Any] = {"limit": max(1, min(limit, 100))}
        if q:
            if mode in {"chunk", "chunk_id"}:
                conditions.append("toLower(c.chunk_id) CONTAINS toLower($q)")
            elif mode in {"article", "article_id"}:
                conditions.append("toLower(coalesce(c.article_id, a.article_id, '')) CONTAINS toLower($q)")
            elif mode in {"concept", "entity"}:
                conditions.append(
                    "EXISTS { MATCH (c)-[:MENTIONS]->(e:Entity) WHERE toLower(e.name) CONTAINS toLower($q) }"
                )
            else:  # all / scientific text
                conditions.append(
                    "(toLower(c.chunk_id) CONTAINS toLower($q) OR toLower(c.text) CONTAINS toLower($q) "
                    "OR toLower(coalesce(c.article_id, '')) CONTAINS toLower($q) "
                    "OR toLower(coalesce(a.title, '')) CONTAINS toLower($q))"
                )
            params["q"] = q
        if article:
            conditions.append("coalesce(c.article_id, a.article_id, '') = $article_id")
            params["article_id"] = article
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        cypher = f"""
            MATCH (c:Chunk)
            OPTIONAL MATCH (a:Article)-[:HAS_CHUNK]->(c)
            WITH c, a
            {where}
            RETURN c.chunk_id AS chunk_id, coalesce(c.article_id, a.article_id, '') AS article_id,
                   left(c.text, 240) AS preview, a.title AS article_title,
                   a.pub_date AS article_pub_date
            ORDER BY c.chunk_id LIMIT $limit
        """
        return repo.run(cypher, params)

    return _with_repo(read)


def sample_chunks(limit: int = 12) -> list[dict[str, Any]]:
    """Real connected samples for graph sample selection; never fabricated."""

    def read(repo: Neo4jRepository) -> list[dict[str, Any]]:
        connected = repo.run(
            """
            MATCH (c:Chunk)-[:MENTIONS]->(:Entity)
            WITH c, count(*) AS degree
            ORDER BY degree DESC, c.chunk_id ASC
            LIMIT $limit
            RETURN c.chunk_id AS chunk_id, coalesce(c.article_id, '') AS article_id,
                   left(c.text, 180) AS preview, degree
            """,
            {"limit": max(1, min(limit, 50))},
        )
        if connected:
            return connected
        return repo.run(
            """
            MATCH (c:Chunk)
            RETURN c.chunk_id AS chunk_id, coalesce(c.article_id, '') AS article_id,
                   left(c.text, 180) AS preview, 0 AS degree
            ORDER BY c.chunk_id LIMIT $limit
            """,
            {"limit": max(1, min(limit, 50))},
        )

    return _with_repo(read)


def evidence_chunks(
    query: str = "",
    *,
    article_id: str = "",
    strategy: str = "",
    offset: int = 0,
    limit: int = 25,
    concept: bool = False,
) -> dict[str, Any]:
    """Server-side Evidence Explorer search + pagination over real Neo4j chunks."""

    def read(repo: Neo4jRepository) -> dict[str, Any]:
        q = query.strip()
        article = article_id.strip()
        strat = strategy.strip()
        conditions = []
        params: dict[str, Any] = {"offset": max(0, offset), "limit": max(1, min(limit, 100))}
        if q:
            if concept:
                conditions.append(
                    "EXISTS { MATCH (c)-[:MENTIONS]->(e:Entity) WHERE toLower(e.name) CONTAINS toLower($q) }"
                )
            else:
                conditions.append(
                    "(toLower(c.chunk_id) CONTAINS toLower($q) OR toLower(c.text) CONTAINS toLower($q) "
                    "OR toLower(coalesce(c.article_id, '')) CONTAINS toLower($q) "
                    "OR toLower(coalesce(a.title, '')) CONTAINS toLower($q))"
                )
            params["q"] = q
        if article:
            conditions.append("coalesce(c.article_id, a.article_id, '') = $article_id")
            params["article_id"] = article
        if strat:
            conditions.append("c.chunk_id CONTAINS ('::' + $strategy + '::')")
            params["strategy"] = strat
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        match = "MATCH (c:Chunk) OPTIONAL MATCH (a:Article)-[:HAS_CHUNK]->(c) "
        filtered = match + (("WITH c, a\n" + where + "\n") if where else "")
        count_rows = repo.run(
            filtered + "RETURN count(DISTINCT c) AS total",
            params,
        )
        total = int((count_rows[0] if count_rows else {}).get("total") or 0)
        page_params = {k: v for k, v in params.items() if k not in {"offset", "limit"}}
        page_params.update({"offset": max(0, offset), "limit": max(1, min(limit, 100))})
        items = repo.run(
            filtered
            + """
            WITH DISTINCT c, a
            RETURN c.chunk_id AS chunk_id, coalesce(c.article_id, a.article_id, '') AS article_id,
                   a.title AS article_title, a.pub_date AS article_pub_date,
                   left(c.text, 320) AS preview, c.text AS text
            ORDER BY c.chunk_id SKIP $offset LIMIT $limit
            """,
            page_params,
        )
        return {"items": items, "total": total, "offset": max(0, offset), "limit": max(1, min(limit, 100))}

    return _with_repo(read)


def article_details(article_id: str, *, limit: int = 12) -> dict[str, Any]:
    """Required article inspector fields; missing title/date remain None."""

    def read(repo: Neo4jRepository) -> dict[str, Any]:
        aid = article_id.strip()
        base = repo.run(
            """
            MATCH (a:Article {article_id: $aid})
            RETURN a.article_id AS article_id, a.title AS title, a.pub_date AS pub_date
            """,
            {"aid": aid},
        )
        if not base:
            return {"article_id": aid, "title": None, "pub_date": None, "related_chunks": [], "found": False}
        related = repo.run(
            """
            MATCH (a:Article {article_id: $aid})-[:HAS_CHUNK]->(c:Chunk)
            RETURN c.chunk_id AS chunk_id, left(c.text, 280) AS preview,
                   coalesce(c.article_id, a.article_id, '') AS article_id
            ORDER BY c.chunk_id LIMIT $limit
            """,
            {"aid": aid, "limit": max(1, min(limit, 50))},
        )
        related_count = repo.run(
            "MATCH (a:Article {article_id: $aid})-[:HAS_CHUNK]->(c:Chunk) RETURN count(c) AS n",
            {"aid": aid},
        )
        return {
            **base[0],
            "related_chunks": related,
            "related_chunk_count": int((related_count[0] if related_count else {}).get("n") or 0),
            "found": True,
        }

    return _with_repo(read)


def chunk_details(chunk_id: str, *, limit: int = 12) -> dict[str, Any]:
    """Required chunk inspector: text, parent, entities, similar chunks, provenance handled by caller."""

    def read(repo: Neo4jRepository) -> dict[str, Any]:
        cid = chunk_id.strip()
        base = repo.run(
            """
            MATCH (c:Chunk {chunk_id: $cid})
            OPTIONAL MATCH (a:Article)-[:HAS_CHUNK]->(c)
            RETURN c.chunk_id AS chunk_id, c.text AS text,
                   coalesce(c.article_id, a.article_id, '') AS article_id,
                   c.article_id AS chunk_article_id, a.title AS article_title, a.pub_date AS article_pub_date,
                   a.article_id AS parent_article_id
            """,
            {"cid": cid},
        )
        if not base:
            return {"chunk_id": cid, "found": False, "related_entities": [], "similar_chunks": []}
        entities = repo.run(
            """
            MATCH (c:Chunk {chunk_id: $cid})-[:MENTIONS]->(e:Entity)
            RETURN DISTINCT e.name AS name, e.type AS type, e.name AS entity_name, e.type AS entity_type
            ORDER BY name LIMIT $limit
            """,
            {"cid": cid, "limit": max(1, min(limit, 50))},
        )
        similar = repo.run(
            """
            MATCH (c:Chunk {chunk_id: $cid})-[r:SEMANTIC_SIMILAR]-(other:Chunk)
            WHERE other.chunk_id <> $cid
            RETURN DISTINCT other.chunk_id AS chunk_id, left(other.text, 240) AS preview,
                   coalesce(other.article_id, '') AS article_id, r.score AS score
            ORDER BY score DESC LIMIT $limit
            """,
            {"cid": cid, "limit": max(1, min(limit, 50))},
        )
        return {**base[0], "related_entities": entities, "similar_chunks": similar, "found": True}

    return _with_repo(read)


def entity_details(
    *,
    entity_id: str | None = None,
    name: str | None = None,
    entity_type: str | None = None,
    limit: int = 12,
) -> dict[str, Any]:
    """Required entity inspector fields; synthetic rendered IDs are not treated as Neo4j keys."""

    if name is None and entity_id and entity_id.startswith("entity::"):
        rest = entity_id[len("entity::") :]
        if "::" in rest:
            inferred_name, inferred_type = rest.rsplit("::", 1)
            name = inferred_name
            entity_type = entity_type or inferred_type
    entity_name = (name or "").strip()
    etype = (entity_type or "").strip()

    def read(repo: Neo4jRepository) -> dict[str, Any]:
        type_condition = "AND e.type = $entity_type" if etype else ""
        match_entity = "MATCH (e:Entity) WHERE e.name = $name " + type_condition + " "
        if not entity_name:
            return {"name": None, "type": etype or None, "related_chunks": [], "related_articles": [], "found": False}
        params: dict[str, Any] = {"name": entity_name, "entity_type": etype, "limit": max(1, min(limit, 50))}
        base = repo.run(
            match_entity + "RETURN e.name AS name, e.type AS type, e.type AS entity_type LIMIT 1",
            params,
        )
        if not base:
            return {
                "name": entity_name,
                "type": etype or None,
                "entity_type": etype or None,
                "related_chunks": [],
                "related_articles": [],
                "found": False,
            }
        chunks = repo.run(
            match_entity
            + """
            MATCH (c:Chunk)-[:MENTIONS]->(e)
            OPTIONAL MATCH (a:Article)-[:HAS_CHUNK]->(c)
            RETURN DISTINCT c.chunk_id AS chunk_id, left(c.text, 240) AS preview,
                   coalesce(c.article_id, a.article_id, '') AS article_id, a.title AS article_title
            ORDER BY chunk_id LIMIT $limit
            """,
            params,
        )
        articles = repo.run(
            match_entity
            + """
            MATCH (c:Chunk)-[:MENTIONS]->(e)
            MATCH (a:Article)-[:HAS_CHUNK]->(c)
            RETURN DISTINCT a.article_id AS article_id, a.title AS title, a.pub_date AS pub_date
            ORDER BY article_id LIMIT $limit
            """,
            params,
        )
        return {**base[0], "related_chunks": chunks, "related_articles": articles, "found": True}

    return _with_repo(read)


def relationships(chunk_id: str) -> list[dict[str, Any]]:
    """Accurate incident relationship list for a selected real Chunk."""

    def read(repo: Neo4jRepository) -> list[dict[str, Any]]:
        return repo.run(
            """
            MATCH (c:Chunk {chunk_id: $cid})-[r]-(other)
            RETURN type(r) AS label, startNode(r) = c AS outgoing,
                   labels(other) AS other_labels,
                   coalesce(other.chunk_id, other.article_id, other.name, '') AS other_id,
                   coalesce(other.name, other.title, other.text, '') AS other_label,
                   properties(r) AS relationship_properties
            LIMIT 100
            """,
            {"cid": chunk_id},
        )

    return _with_repo(read)


def graph_from_retrieval(chunks, *, max_chunks: int = 24) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Same conversion semantics as frontend `buildGraphFromChunks`, rendered for agraph."""
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    edge_ids: set[str] = set()

    def short(s: str) -> str:
        if len(s) <= 18:
            return s
        parts = s.split("::")
        return parts[-1] if len(parts) > 1 else s[:16] + "…"

    def add_node(n: dict[str, Any]) -> None:
        nodes.setdefault(str(n["id"]), n)

    def add_edge(e: dict[str, Any]) -> None:
        if e["id"] not in edge_ids:
            edge_ids.add(str(e["id"]))
            edges.append(e)

    for c in chunks[:max_chunks]:
        chunk_id = c.chunk_id if hasattr(c, "chunk_id") else str(c["chunk_id"])
        article_id = c.article_id if hasattr(c, "article_id") else str(c.get("article_id") or "")
        score = c.score if hasattr(c, "score") else c.get("score")
        add_node(
            {
                "id": chunk_id,
                "label": short(chunk_id),
                "type": "Chunk",
                "chunk_id": chunk_id,
                "article_id": article_id,
                "score": score,
            }
        )
        if article_id:
            add_node({"id": article_id, "label": short(article_id), "type": "Article", "article_id": article_id})
            add_edge(
                {"id": f"{article_id}->{chunk_id}", "source": article_id, "target": chunk_id, "label": "HAS_CHUNK"}
            )
    return list(nodes.values()), edges

"""Vector similarity search over the Neo4j vector index."""

from __future__ import annotations

VECTOR_SEARCH = (
    "CALL db.index.vector.queryNodes($index_name, $k, $embedding) "
    "YIELD node, score "
    "RETURN node.chunk_id AS chunk_id, node.article_id AS article_id, node.text AS text, "
    "node.embedding AS embedding, score AS vector_score ORDER BY score DESC"
)

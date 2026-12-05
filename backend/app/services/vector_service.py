"""Vector similarity search over the Neo4j vector index."""

from __future__ import annotations

from app.core.config import get_settings
from app.repositories.neo4j_repository import Neo4jRepository

VECTOR_SEARCH = (
    "CALL db.index.vector.queryNodes($index_name, $k, $embedding) "
    "YIELD node, score "
    "RETURN node.chunk_id AS chunk_id, node.article_id AS article_id, node.text AS text, "
    "node.embedding AS embedding, score AS vector_score ORDER BY score DESC"
)

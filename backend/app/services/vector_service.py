"""Vector similarity search over the Neo4j vector index."""

from __future__ import annotations

VECTOR_SEARCH = """
CALL db.index.vector.queryNodes($index_name, $k, $embedding)
YIELD node, score
OPTIONAL MATCH (a:Article)-[:HAS_CHUNK]->(node)
RETURN node.chunk_id AS chunk_id,
       coalesce(node.article_id, a.article_id, '') AS article_id,
       node.text AS text,
       node.embedding AS embedding,
       score AS vector_score,
       a.title AS article_title,
       a.pub_date AS article_pub_date
ORDER BY score DESC
"""

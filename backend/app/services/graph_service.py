"""Neo4j knowledge graph construction + validation. Idempotent MERGE, batched UNWIND, retry."""

from __future__ import annotations

import json

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.repositories.neo4j_repository import Neo4jRepository

logger = get_logger(__name__)

EMBEDDING_DIM = 384

# ---- schema ----
CONSTRAINTS = [
    "CREATE CONSTRAINT article_id_unique IF NOT EXISTS FOR (a:Article) REQUIRE a.article_id IS UNIQUE",
    "CREATE CONSTRAINT chunk_id_unique IF NOT EXISTS FOR (c:Chunk) REQUIRE c.chunk_id IS UNIQUE",
    "CREATE CONSTRAINT entity_key_unique IF NOT EXISTS FOR (e:Entity) REQUIRE (e.name, e.type) IS UNIQUE",
]

MERGE_ARTICLE = """
UNWIND $rows AS row
MERGE (a:Article {article_id: row.article_id})
  ON CREATE SET a.title = row.title, a.pub_date = row.pub_date
  ON MATCH  SET a.title = coalesce(row.title, a.title), a.pub_date = coalesce(row.pub_date, a.pub_date)
"""

MERGE_CHUNK = """
UNWIND $rows AS row
MERGE (c:Chunk {chunk_id: row.chunk_id})
  ON CREATE SET c.text = row.text, c.embedding = row.embedding, c.article_id = row.article_id
  ON MATCH  SET c.text = row.text, c.embedding = row.embedding, c.article_id = row.article_id
WITH c, row
MATCH (a:Article {article_id: row.article_id})
MERGE (a)-[:HAS_CHUNK]->(c)
"""

MERGE_MENTION = """
UNWIND $rows AS row
MERGE (c:Chunk {chunk_id: row.chunk_id})
MERGE (e:Entity {name: row.name, type: row.type})
MERGE (c)-[:MENTIONS]->(e)
"""

MERGE_SEMANTIC_SIMILAR = """
UNWIND $rows AS row
MATCH (a:Chunk {chunk_id: row.a})
MATCH (b:Chunk {chunk_id: row.b})
MERGE (a)-[r:SEMANTIC_SIMILAR]->(b)
  ON CREATE SET r.score = row.score
  ON MATCH  SET r.score = row.score
"""


def vector_index_ddl(name: str, dim: int = EMBEDDING_DIM) -> str:
    return (
        f"CREATE VECTOR INDEX {name} IF NOT EXISTS FOR (c:Chunk) ON (c.embedding) "
        f"OPTIONS {{ indexConfig: {{ `vector.dimensions`: {dim}, `vector.similarity_function`: 'cosine' }} }}"
    )


class GraphService:
    def __init__(self, repo: Neo4jRepository | None = None) -> None:
        self.repo = repo or Neo4jRepository()
        self._settings = get_settings()

    def init_schema(self) -> None:
        for c in CONSTRAINTS:
            self.repo.run_write(c)
        name = self._settings.vector_index_name
        self.repo.run_write(vector_index_ddl(name, self._settings.embedding_dimension))
        logger.info("Schema + vector index '%s' ensured", name)

    def clear_graph(self) -> None:
        """Destructive reset (NOT called automatically)."""
        self.repo.run_write("MATCH (n) DETACH DELETE n")

    # ---- ingestion ----
    def ingest_articles(self, articles: list[dict], *, batch_size: int | None = None) -> int:
        rows = [{"article_id": a["article_id"], "title": a.get("title"), "pub_date": a.get("pub_date")} for a in articles]
        return self.repo.batched_write(MERGE_ARTICLE, rows, batch_size=batch_size)

    def ingest_chunks(self, chunks: list[dict], *, batch_size: int | None = None) -> int:
        rows = [
            {
                "chunk_id": c["chunk_id"],
                "text": c["text"],
                "article_id": c["article_id"],
                "embedding": _as_float_list(c["embedding"]),
            }
            for c in chunks
        ]
        return self.repo.batched_write(MERGE_CHUNK, rows, batch_size=batch_size)

    def ingest_mentions(self, mentions: list[dict], *, batch_size: int | None = None) -> int:
        return self.repo.batched_write(MERGE_MENTION, mentions, batch_size=batch_size)

    def create_semantic_similarities(self, chunks: list[dict], *, threshold: float | None = None,
                                     block: int = 512, batch_size: int | None = None) -> int:
        """Cosine similarity strictly > threshold (documented 0.85). Emit one pair per qualifying pair."""
        thr = self._settings.semantic_similarity_threshold if threshold is None else threshold
        ids = [c["chunk_id"] for c in chunks]
        emb = np.asarray([_as_float_list(c["embedding"]) for c in chunks], dtype=np.float32)
        if emb.shape[0] == 0:
            return 0
        norms = np.linalg.norm(emb, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        unit = emb / norms
        n = len(ids)
        pairs: list[dict] = []
        for start in range(0, n, block):
            end = min(n, start + block)
            sims = unit[start:end] @ unit.T  # (b, n)
            for local_i in range(end - start):
                i = start + local_i
                row = sims[local_i]
                # strictly greater than threshold, j > i to avoid dup/self
                js = np.where(row > thr)[0]
                for j in js:
                    if int(j) > i:
                        pairs.append({"a": ids[i], "b": ids[int(j)], "score": float(row[int(j)])})
        logger.info("Semantic-similar pairs (sim > %s): %d", thr, len(pairs))
        if not pairs:
            return 0
        return self.repo.batched_write(MERGE_SEMANTIC_SIMILAR, pairs, batch_size=batch_size)

    # ---- validation ----
    def stats(self) -> dict[str, object]:
        def scalar(q: str) -> int:
            v = self.repo.scalar(q)
            return int(v) if v is not None else 0

        return {
            "articles": scalar("MATCH (a:Article) RETURN count(a) AS c"),
            "chunks": scalar("MATCH (c:Chunk) RETURN count(c) AS c"),
            "entities": scalar("MATCH (e:Entity) RETURN count(e) AS c"),
            "has_chunk": scalar("MATCH ()-[r:HAS_CHUNK]->() RETURN count(r) AS c"),
            "mentions": scalar("MATCH ()-[r:MENTIONS]->() RETURN count(r) AS c"),
            "semantic_similar": scalar("MATCH ()-[r:SEMANTIC_SIMILAR]->() RETURN count(r) AS c"),
        }

    def validate_embeddings(self) -> dict[str, object]:
        bad = self.repo.scalar(
            "MATCH (c:Chunk) WHERE c.embedding IS NULL OR size(c.embedding) <> $dim RETURN count(c) AS c",
            {"dim": self._settings.embedding_dimension}, field="c",
        )
        total = self.repo.scalar("MATCH (c:Chunk) RETURN count(c) AS c")
        return {"chunks": int(total or 0), "chunks_with_bad_or_missing_embedding": int(bad or 0),
                "embedding_dimension": self._settings.embedding_dimension}

    def vector_index_status(self) -> list[dict]:
        return self.repo.run("SHOW INDEXES YIELD name, type, state, entityType, labelsOrTypes, properties "
                             "WHERE type = 'VECTOR' RETURN name, state, labelsOrTypes, properties")


def _as_float_list(emb) -> list[float]:
    if isinstance(emb, str):
        emb = json.loads(emb)
    arr = np.asarray(emb, dtype=np.float32).reshape(-1)
    if arr.shape[0] != EMBEDDING_DIM:
        raise ValueError(f"embedding dim {arr.shape[0]} != {EMBEDDING_DIM}")
    return [float(x) for x in arr]

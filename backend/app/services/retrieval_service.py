"""GraphRAG retrieval. `retrieve(query, top_k=5, expand_graph=True)`."""

from __future__ import annotations

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.retrieval import GraphExpansionStatus, RetrievalResponse, RetrievedChunk
from app.repositories.neo4j_repository import Neo4jRepository
from app.services.embedding_service import embedding_service
from app.services.latency import measure
from app.services.reranking_service import (
    fuse_score,
    fusion_params,
    graph_relevance,
    rank,
)
from app.services.vector_service import VECTOR_SEARCH

logger = get_logger(__name__)

# documented depth-2 traversal pattern (preserved verbatim inside queries)
MENTIONS_PATTERN = "(:Chunk)-[:MENTIONS]->(:Entity)<-[:MENTIONS]-(:Chunk)"

HOP1_QUERY = """
MATCH (seed:Chunk)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(other:Chunk)
WHERE seed.chunk_id IN $seed_ids AND other.chunk_id <> seed.chunk_id
OPTIONAL MATCH (other_article:Article)-[:HAS_CHUNK]->(other)
RETURN DISTINCT other.chunk_id AS chunk_id,
       coalesce(other.article_id, other_article.article_id, '') AS article_id,
       other.text AS text, other.embedding AS embedding,
       other_article.title AS article_title, other_article.pub_date AS article_pub_date
"""

HOP2_QUERY = """
MATCH (seed:Chunk)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(other:Chunk)
WHERE seed.chunk_id IN $seed_ids AND NOT other.chunk_id IN $exclude AND other.chunk_id <> seed.chunk_id
WITH DISTINCT other
OPTIONAL MATCH (other_article:Article)-[:HAS_CHUNK]->(other)
RETURN other.chunk_id AS chunk_id,
       coalesce(other.article_id, other_article.article_id, '') AS article_id,
       other.text AS text, other.embedding AS embedding,
       other_article.title AS article_title, other_article.pub_date AS article_pub_date
"""

ARTICLE_QUERY = "MATCH (c:Chunk {chunk_id: $cid}) RETURN c.article_id AS article_id, c.text AS text, c.embedding AS embedding"


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


class RetrievalService:
    def __init__(self, repo: Neo4jRepository | None = None) -> None:
        self.repo = repo or Neo4jRepository()

    # ---------------- main API ----------------
    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        expand_graph: bool = True,
        *,
        alpha: float | None = None,
        beta: float | None = None,
    ) -> RetrievalResponse:
        if top_k <= 0:
            raise ValueError("top_k must be > 0")
        if not query.strip():
            raise ValueError("query must not be blank")
        a, b = fusion_params()
        alpha = a if alpha is None else alpha
        beta = b if beta is None else beta
        if abs((alpha + beta) - 1.0) > 1e-6:
            raise ValueError(f"alpha + beta must equal 1; got {alpha}+{beta}")

        # STEP 1+2: embed query (same model) + vector search top-k
        with measure("query_embedding"):
            q_emb = embedding_service.embed_one(query)
        q_vec = np.asarray(q_emb, dtype=np.float32)
        index_name = get_settings().vector_index_name
        with measure("vector_search"):
            rows = self.repo.run(VECTOR_SEARCH, {"index_name": index_name, "k": top_k, "embedding": q_emb})

        seeds: list[RetrievedChunk] = []
        seed_vecs: dict[str, np.ndarray] = {}
        for r in rows:
            cid = r["chunk_id"]
            emb = np.asarray(r.get("embedding") or q_emb, dtype=np.float32)
            seed_vecs[cid] = emb
            v = _normalize_similarity(_cosine(q_vec, emb))
            seeds.append(
                RetrievedChunk(
                    chunk_id=cid, article_id=r.get("article_id") or "", text=r.get("text") or "",
                    article_title=r.get("article_title"), article_pub_date=r.get("article_pub_date"),
                    similarity_score=v, graph_relevance=1.0, graph_distance=0, score=v, source="vector",
                )
            )

        # initial vector results snapshot
        initial = [c.model_copy() for c in seeds]

        status = GraphExpansionStatus.DISABLED
        expanded: list[RetrievedChunk] = []
        error: str | None = None

        if expand_graph and seeds:
            # STEP 3: depth-2 graph expansion with cycle + duplicate handling; FAILURE-TOLERANT
            try:
                with measure("graph_expansion"):
                    expanded = self._expand_graph(seeds, q_vec, seed_vecs)
                status = GraphExpansionStatus.SUCCESS if expanded else GraphExpansionStatus.EMPTY
            except Exception as exc:  # noqa: BLE001 - preserve vector results, report failure
                logger.error("Graph expansion failed; preserving vector results: %s", exc)
                status = GraphExpansionStatus.FAILED
                error = str(exc)
                expanded = []

        # STEP 4+5: merge seeds + expanded, dedup by stable chunk_id, rerank fused score
        merged: dict[str, RetrievedChunk] = {}
        for c in seeds:
            merged[c.chunk_id] = c
        for c in expanded:
            existing = merged.get(c.chunk_id)
            if existing is not None:
                # chunk found both as seed and via graph: keep best distance, mark 'both'
                existing.source = "both"
                existing.graph_distance = min(existing.graph_distance or 0, c.graph_distance or 99)
                existing.graph_relevance = graph_relevance(existing.graph_distance)
            else:
                merged[c.chunk_id] = c

        # mark expanded-only source
        seed_ids = {c.chunk_id for c in seeds}
        graph_expanded_snapshot: list[RetrievedChunk] = []
        for cid, c in merged.items():
            if cid not in seed_ids:
                c.source = "graph"
                graph_expanded_snapshot.append(c.model_copy())

        final = rank(list(merged.values()), alpha, beta)

        # cap final output; seeds + high-scoring expanded; keep at least top_k and >=10 for eval.
        # expand_graph affects CONTENT + scores; output remains bounded. No entity-degree cutoff applied.
        cap = max(top_k, 10)
        final = final[:cap]

        return RetrievalResponse(
            query=query, top_k=top_k, expand_graph=expand_graph, alpha=alpha, beta=beta,
            initial_vector_results=initial,
            graph_expanded_results=graph_expanded_snapshot,
            final_ranked_chunks=final,
            source_article_ids=sorted({c.article_id for c in final if c.article_id}),
            chunk_ids=[c.chunk_id for c in final],
            graph_expansion_status=status,
            graph_expansion_error=error,
        )

    # ---------------- graph expansion ----------------
    def _expand_graph(self, seeds: list[RetrievedChunk], q_vec: np.ndarray,
                      seed_vecs: dict[str, np.ndarray]) -> list[RetrievedChunk]:
        seed_ids = [c.chunk_id for c in seeds]
        max_depth = get_settings().graph_expansion_depth  # 2

        def score_other(r: dict, d: int) -> RetrievedChunk:
            cid = r["chunk_id"]
            emb = np.asarray(r.get("embedding") or seed_vecs.get(cid) or q_vec, dtype=np.float32)
            v = _normalize_similarity(_cosine(q_vec, emb))
            g = graph_relevance(d)
            return RetrievedChunk(
                chunk_id=cid, article_id=r.get("article_id") or "", text=r.get("text") or "",
                article_title=r.get("article_title"), article_pub_date=r.get("article_pub_date"),
                similarity_score=v, graph_relevance=g, graph_distance=d,
                score=fuse_score(v, g, *fusion_params()), source="graph",
            )

        results: dict[str, RetrievedChunk] = {}
        seen = set(seed_ids)

        # hop 1: preserved documented pattern
        hop1_rows = self.repo.run(HOP1_QUERY, {"seed_ids": seed_ids})
        hop1_ids: list[str] = []
        for r in hop1_rows:
            cid = r["chunk_id"]
            if cid in seen:
                continue
            seen.add(cid)
            hop1_ids.append(cid)
            results[cid] = score_other(r, 1)

        # hop 2 (max depth 2): pattern again from hop-1 chunks, exclude cycles + dups
        if max_depth >= 2 and hop1_ids:
            hop2_rows = self.repo.run(HOP2_QUERY, {"seed_ids": hop1_ids, "exclude": list(seen)})
            for r in hop2_rows:
                cid = r["chunk_id"]
                if cid in seen:
                    continue
                seen.add(cid)
                results[cid] = score_other(r, 2)

        return list(results.values())


def _normalize_similarity(cosine: float) -> float:
    return max(0.0, min(1.0, (cosine + 1.0) / 2.0))


def retrieve(query: str, top_k: int = 5, expand_graph: bool = True, **kwargs) -> RetrievalResponse:
    """Module-level convenience matching the required signature."""
    service = RetrievalService()
    try:
        return service.retrieve(query, top_k=top_k, expand_graph=expand_graph, **kwargs)
    finally:
        service.repo.close()

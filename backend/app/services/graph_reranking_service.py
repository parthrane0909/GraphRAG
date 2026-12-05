"""Phase 5: Neo4j GDS graph-based reranking. PageRank (default) or Betweenness; centrality + retrieval."""

from __future__ import annotations

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.retrieval import RetrievedChunk
from app.repositories.neo4j_repository import Neo4jRepository
from app.services.reranking_service import apply_centrality

logger = get_logger(__name__)

PROJECTION = "graphrag_rerank"


class GraphRerankingService:
    def __init__(self, repo: Neo4jRepository | None = None) -> None:
        self.repo = repo or Neo4jRepository()
        self._settings = get_settings()

    def project_subgraph(self, chunk_ids: list[str], name: str = PROJECTION) -> str:
        """Project retrieved subgraph (chunks + entities) into a GDS in-memory graph."""
        # drop existing projection
        self.repo.run(f"CALL gds.graph.drop('{name}', false) YIELD graphName RETURN graphName")
        # Cypher projection limited to retrieved chunks + their connected entities
        query = """
        CALL gds.graph.project.cypher(
          $name,
          'MATCH (n) WHERE (n:Chunk AND n.chunk_id IN $chunkIds) OR (n:Entity AND EXISTS { MATCH (c:Chunk)-[:MENTIONS]->(n) WHERE c.chunk_id IN $chunkIds }) RETURN id(n) AS id',
          'MATCH (a)-[r:MENTIONS|SEMANTIC_SIMILAR]-(b) RETURN id(a) AS source, id(b) AS target, type(r) AS type',
          { parameters: { chunkIds: $chunkIds }, validateRelationships: false }
        )
        YIELD graphName RETURN graphName
        """
        try:
            self.repo.run(query, {"name": name, "chunkIds": chunk_ids})
        except Exception as exc:  # noqa: BLE001
            logger.error("GDS projection failed: %s", exc)
            raise
        return name

    def centrality(self, chunk_ids: list[str], algorithm: str | None = None, name: str = PROJECTION) -> dict[str, float]:
        """Return {chunk_id: raw_centrality}. Projects subgraph, runs PageRank/Betweenness, drops projection."""
        if not chunk_ids:
            return {}
        algo = (algorithm or self._settings.centrality_algorithm).lower()
        try:
            self.project_subgraph(chunk_ids, name)
        except Exception:  # noqa: BLE001
            return {cid: 0.0 for cid in chunk_ids}

        try:
            if algo == "betweenness":
                cypher = (
                    f"CALL gds.betweenness.stream('{name}') YIELD nodeId, score "
                    "RETURN gds.util.asNode(nodeId) AS n, score"
                )
            else:  # pagerank
                cypher = (
                    f"CALL gds.pageRank.stream('{name}') YIELD nodeId, score "
                    "RETURN gds.util.asNode(nodeId) AS n, score"
                )
            rows = self.repo.run(cypher)
        except Exception as exc:  # noqa: BLE001
            logger.error("GDS centrality (%s) failed: %s; centrality=0", algo, exc)
            rows = []
        finally:
            try:
                self.repo.run(f"CALL gds.graph.drop('{name}', false) YIELD graphName RETURN graphName")
            except Exception:  # noqa: BLE001
                pass

        scores: dict[str, float] = {cid: 0.0 for cid in chunk_ids}
        for r in rows:
            node = r.get("n")
            cid = None
            if node is not None:
                try:
                    cid = node.get("chunk_id") if hasattr(node, "get") else None
                    if cid is None and hasattr(node, "__getitem__"):
                        cid = node["chunk_id"]
                except Exception:  # noqa: BLE001
                    cid = None
            if cid and cid in scores:
                scores[cid] = float(r.get("score") or 0.0)
        return scores

    def rerank(self, chunks: list[RetrievedChunk], *, algorithm: str | None = None,
               lam: float | None = None) -> list[RetrievedChunk]:
        """S_final(c) = lambda*S_retrieval + (1-lambda)*C(c)."""
        if not chunks:
            return chunks
        lam = self._settings.centrality_lambda if lam is None else lam
        cent = self.centrality([c.chunk_id for c in chunks], algorithm=algorithm)
        return apply_centrality(chunks, cent, lam)


def get_graph_reranking_service() -> GraphRerankingService:
    return GraphRerankingService()

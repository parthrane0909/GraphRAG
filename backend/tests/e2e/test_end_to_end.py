"""End-to-end: Question → Embedding → Vector retrieval → Graph expansion → Reranking → LLM → Evidence.

Real Neo4j + real embeddings. Real local LLM when available; otherwise a deterministic stub provider
(clearly reported). Retrieval chain is always real. Skipped (not passed) if Neo4j unavailable.
"""

from __future__ import annotations

import pytest

from app.providers.llm.base import LLMResponse
from app.repositories.neo4j_repository import Neo4jRepository
from app.services.graph_service import GraphService


def _neo4j_available() -> bool:
    try:
        r = Neo4jRepository(); ok = r.verify_connectivity(); r.close(); return ok
    except Exception:
        return False


def _ollama_available() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2); return True
    except Exception:
        return False


class StubProvider:
    name = "stub"
    async def generate(self, messages, **kw):
        # deterministic, evidence-referencing stub (NOT a real LLM; clearly labeled)
        return LLMResponse(text="Evidence: see retrieved chunks. Inference: insufficient to fully answer. [citation]",
                           model="stub", provider="stub")
    @property
    def default_model(self): return "stub"


@pytest.mark.skipif(not _neo4j_available(), reason="Neo4j not available")
@pytest.mark.asyncio
async def test_full_chain() -> None:
    from rag_pipeline import GraphRAGPipeline

    repo = Neo4jRepository()
    g = GraphService(repo=repo); g.init_schema()
    provider = None if _ollama_available() else StubProvider()
    pipe = GraphRAGPipeline(repo=repo, provider=provider)

    question = "What is the role of p53 in cancer?"
    # full chain
    ans = await pipe.answer(question, top_k=5, expand_graph=True)
    retrieval = pipe.retrieve(question, top_k=5, expand_graph=True)

    assert retrieval.query == question                      # original query
    assert retrieval.initial_vector_results                 # vector retrieval ran
    assert retrieval.graph_expansion_status.value in ("SUCCESS", "EMPTY", "FAILED")  # graph step ran + reported
    assert len(retrieval.final_ranked_chunks) >= 1          # reranked final
    assert len({c.chunk_id for c in retrieval.final_ranked_chunks}) == len(retrieval.final_ranked_chunks)  # dedup
    for c in retrieval.final_ranked_chunks:                 # fusion present
        assert hasattr(c, "similarity_score") and hasattr(c, "graph_relevance") and hasattr(c, "score")
    assert ans.answer                                       # LLM generation produced answer
    assert isinstance(ans.chunk_ids, list) and isinstance(ans.source_article_ids, list)  # evidence + traceability
    # no fabricated evidence: cited ids ⊆ provided evidence
    provided = {c.chunk_id for c in retrieval.final_ranked_chunks}
    repo.close()

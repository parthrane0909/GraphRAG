"""Full pipeline citation integrity with real pipeline + stubbed external services."""

from __future__ import annotations

import pytest

from app.models.retrieval import GraphExpansionStatus, RetrievalResponse, RetrievedChunk
from app.providers.llm.base import LLMResponse
from rag_pipeline import GraphRAGPipeline


class HallucinatingProvider:
    name = "test"

    async def generate(self, messages, **kwargs):
        return LLMResponse(text="Supported [A1::c1]. Hallucinated [FAKE::nope]. Other [999].", model="test", provider="test")

    @property
    def default_model(self): return "test"


class FakeRetrieval:
    def retrieve(self, query, top_k=5, expand_graph=True, **kwargs):
        c = RetrievedChunk(chunk_id="c1", article_id="A1", text="p53 is a tumor suppressor.",
                           similarity_score=0.8, graph_relevance=1.0, graph_distance=0, score=0.86)
        return RetrievalResponse(query=query, top_k=top_k, expand_graph=expand_graph, alpha=0.7, beta=0.3,
            initial_vector_results=[c], graph_expanded_results=[], final_ranked_chunks=[c],
            source_article_ids=["A1"], chunk_ids=["c1"], graph_expansion_status=GraphExpansionStatus.SUCCESS)


@pytest.mark.asyncio
async def test_pipeline_strips_unsupported_and_keeps_verified_citations() -> None:
    pipe = GraphRAGPipeline(provider=HallucinatingProvider())
    pipe.retrieval = FakeRetrieval()
    result = await pipe.answer("What is p53?", top_k=1)
    assert "[A1::c1]" in result.answer
    assert "[FAKE::nope]" not in result.answer
    assert "[999]" not in result.answer
    assert len(result.citations) == 1
    assert result.citations[0].article_id == "A1" and result.citations[0].chunk_id == "c1"
    assert result.source_article_ids == ["A1"] and result.chunk_ids == ["c1"]
    pipe.repo.close()

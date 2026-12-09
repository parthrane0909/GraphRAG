from __future__ import annotations

import pytest

from app.models.retrieval import GraphExpansionStatus, RetrievalResponse, RetrievedChunk
from app.providers.llm.base import LLMResponse
from app.services.latency import PHASES, measure, start_request, stop_request
from rag_pipeline import GraphRAGPipeline


class FakeRetrieval:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self.chunks = chunks
        self.calls: list[str] = []

    def retrieve(self, query: str, top_k=5, expand_graph=True, **kwargs):
        self.calls.append(query)
        return RetrievalResponse(
            query=query,
            top_k=top_k,
            expand_graph=expand_graph,
            alpha=0.7,
            beta=0.3,
            initial_vector_results=list(self.chunks),
            graph_expanded_results=[],
            final_ranked_chunks=list(self.chunks),
            source_article_ids=["A1"] if self.chunks else [],
            chunk_ids=[c.chunk_id for c in self.chunks],
            graph_expansion_status=GraphExpansionStatus.SUCCESS if expand_graph else GraphExpansionStatus.DISABLED,
        )


class FakeProvider:
    name = "test"

    async def generate(self, messages, **kwargs):
        return LLMResponse(
            text="Supported [A1::c1]. Hallucinated [FAKE::nope].",
            model="test-model",
            provider="test-provider",
            prompt_tokens=123,
            completion_tokens=45,
            finish_reason="stop",
        )

    @property
    def default_model(self):
        return "test-model"


def chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="c1",
        article_id="A1",
        text="p53 is a tumor suppressor.",
        similarity_score=0.8,
        graph_relevance=1.0,
        graph_distance=0,
        score=0.86,
    )


@pytest.mark.asyncio
async def test_complete_monotonic_timing_and_citation_preservation() -> None:
    pipe = GraphRAGPipeline(provider=FakeProvider())
    pipe.repo.close()
    pipe.retrieval = FakeRetrieval([chunk()])  # type: ignore[assignment]
    result = await pipe.answer("What is p53?", top_k=1)
    timing = result.timing
    assert timing is not None
    phases = timing["phase_timings"]
    for phase in PHASES:
        assert phase in phases
        assert isinstance(phases[phase], float | int)
        assert phases[phase] >= 0
    assert timing["clock"] == "monotonic"
    assert timing["unit"] == "seconds"
    assert phases["query_embedding"] == 0  # FakeRetrieval does not call instrumented embedding; not synthesized.
    assert phases["vector_search"] == 0
    assert phases["graph_expansion"] == 0
    assert phases["query_decomposition"] == 0  # disabled
    assert phases["centrality_reranking"] == 0  # disabled
    assert phases["evidence_construction"] > 0
    assert phases["llm_generation"] > 0
    assert phases["citation_verification"] > 0
    assert phases["total_request"] > 0
    assert timing["details"]["llm_prompt_tokens"] == 123
    assert timing["details"]["llm_completion_tokens"] == 45
    assert timing["details"]["llm_finish_reason"] == "stop"
    assert timing["details"]["verified_citations"] == 1
    # Serialized timing contains no prompt/answer/question/secret payload.
    forbidden = {"prompt", "answer", "question", "api_key", "password", "secret", "token"}
    assert forbidden.isdisjoint(timing["details"])
    assert result.answer.startswith("Supported [A1::c1].")
    assert "[FAKE::nope]" not in result.answer
    assert result.citations[0].article_id == "A1"


@pytest.mark.asyncio
async def test_insufficient_evidence_has_all_timing_phases() -> None:
    pipe = GraphRAGPipeline(provider=FakeProvider())
    pipe.repo.close()
    pipe.retrieval = FakeRetrieval([])  # type: ignore[assignment]
    result = await pipe.answer("What is p53?", top_k=1, expand_graph=False)
    assert result.insufficient_evidence
    timing = result.timing
    assert timing is not None
    for phase in PHASES:
        assert phase in timing["phase_timings"]
    assert timing["phase_timings"]["llm_generation"] == 0
    assert timing["phase_timings"]["citation_verification"] == 0
    assert timing["phase_timings"]["evidence_construction"] == 0
    assert result.citations == [] and result.source_article_ids == []


def test_measure_accumulates_and_resets_monotonic_duration() -> None:
    tracker, token = start_request()
    try:
        with measure("vector_search"):
            pass
        with measure("vector_search"):
            pass
        assert tracker.counts["vector_search"] == 2
        assert tracker.phase_timings["vector_search"] >= 0
        snap = tracker.snapshot(total_request=0.1)
        assert snap["phase_timings"]["vector_search"] >= 0
    finally:
        stop_request(token)

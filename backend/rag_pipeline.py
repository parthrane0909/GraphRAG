"""rag_pipeline.py — Phase 3 deliverable.

Exposes retrieval + grounded generation. `retrieve(query, top_k=5, expand_graph=True)`.

Example:
    from rag_pipeline import GraphRAGPipeline
    pipe = GraphRAGPipeline()
    result = pipe.retrieve("What is the role of p53 in cancer?", top_k=5, expand_graph=True)
    answer = await pipe.answer("What is the role of p53 in cancer?")
"""

from __future__ import annotations

import time

from app.models.generation import GenerationResponse
from app.models.retrieval import RetrievalResponse
from app.repositories.neo4j_repository import Neo4jRepository
from app.services.latency import add_detail, measure, start_request, stop_request
from app.services.llm_service import (
    SYSTEM_PROMPT,
    build_evidence_prompt,
    extract_citations,
    get_llm_provider,
    sanitize_citations,
)
from app.services.query_decomposition_service import QueryDecompositionService

# re-export for convenience
from app.services.retrieval_service import (
    RetrievalService,
    retrieve,  # noqa: F401
)


class GraphRAGPipeline:
    """High-level GraphRAG API."""

    def __init__(self, repo: Neo4jRepository | None = None, provider=None) -> None:
        _init_started = time.monotonic()
        self.repo = repo or Neo4jRepository()
        self.retrieval = RetrievalService(self.repo)
        self.provider = provider or get_llm_provider()
        self.decomposer = QueryDecompositionService(self.provider)
        self.resource_init_seconds = time.monotonic() - _init_started
        self._answer_count = 0

    # ---- retrieval ----
    def retrieve(self, query: str, top_k: int = 5, expand_graph: bool = True, **kwargs) -> RetrievalResponse:
        return self.retrieval.retrieve(query, top_k=top_k, expand_graph=expand_graph, **kwargs)

    # ---- grounded generation ----
    async def answer(
        self,
        question: str,
        *,
        top_k: int = 5,
        expand_graph: bool = True,
        decompose: bool = False,
        graph_rerank: bool = False,
    ) -> GenerationResponse:
        """Run one complete request and attach optional monotonic per-phase timing.

        Retrieval output, scoring, evidence, query decomposition, centrality, prompts,
        generation, and citation verification are unchanged. Timing never contains
        question/answer/prompt/secret payloads. `timing=None` remains valid for older callers.
        """
        tracking, token = start_request()
        started = time.monotonic()
        first_request_on_instance = self._answer_count == 0
        tracking.phase_timings["resource_init"] = self.resource_init_seconds if first_request_on_instance else 0.0
        tracking.details["first_request_on_instance"] = first_request_on_instance
        tracking.details["pipeline_resource_init_seconds"] = round(self.resource_init_seconds, 6)
        tracking.details["embedding_loaded_at_start"] = _embedding_loaded_at_start()
        try:
            result = await self._answer(
                question,
                top_k=top_k,
                expand_graph=expand_graph,
                decompose=decompose,
                graph_rerank=graph_rerank,
            )
            total_request = time.monotonic() - started
            snapshot = tracking.snapshot(total_request=total_request)
            # Preserve required flat keys + richer metadata; all numeric phase values are monotonic seconds.
            snapshot["resource_init_seconds"] = round(self.resource_init_seconds, 6)
            snapshot["total_request_including_resource_init"] = round(
                total_request + (self.resource_init_seconds if first_request_on_instance else 0.0), 6
            )
            snapshot["request_params"] = {
                "top_k": top_k,
                "expand_graph": expand_graph,
                "decompose": decompose,
                "graph_rerank": graph_rerank,
            }
            result.timing = snapshot
            self._answer_count += 1
            return result
        finally:
            stop_request(token)

    async def _answer(
        self,
        question: str,
        *,
        top_k: int = 5,
        expand_graph: bool = True,
        decompose: bool = False,
        graph_rerank: bool = False,
    ) -> GenerationResponse:
        from app.providers.llm.base import LLMMessage

        question = question.strip()
        subqueries: list[str] | None = None
        retrieval_view: RetrievalResponse
        retrieval_calls = 0

        def _retrieve(query: str) -> RetrievalResponse:
            nonlocal retrieval_calls
            with measure("retrieval_total"):
                response = self.retrieve(query, top_k=top_k, expand_graph=expand_graph)
            retrieval_calls += 1
            return response

        if decompose:
            with measure("query_decomposition"):
                d = await self.decomposer.decompose(question)
            if d["complex"] and d["subquestions"]:
                subqueries = d["subquestions"]
                responses = [_retrieve(q) for q in d["subquestions"]]
                responses.append(_retrieve(d["original_question"]))
                chunks = _merge_dedup([r.final_ranked_chunks for r in responses])
                expansion_status = responses[0].graph_expansion_status
                original = responses[-1]
                retrieval_view = original.model_copy(
                    update={"query": question, "final_ranked_chunks": chunks[: max(top_k, 10)]}
                )
            else:
                r = _retrieve(question)
                chunks = r.final_ranked_chunks
                expansion_status = r.graph_expansion_status
                retrieval_view = r
        else:
            r = _retrieve(question)
            chunks = r.final_ranked_chunks
            expansion_status = r.graph_expansion_status
            retrieval_view = r

        if graph_rerank and chunks:
            from app.services.graph_reranking_service import GraphRerankingService

            with measure("centrality_reranking"):
                chunks = GraphRerankingService(self.repo).rerank(chunks)

        evidence_chunks = chunks[: max(1, top_k)]  # ground on top evidence; no noise flooding
        add_detail("evidence_chunks_used", len(evidence_chunks))
        add_detail("retrieval_calls", retrieval_calls)

        if not evidence_chunks:
            return GenerationResponse(
                question=question,
                answer="Insufficient evidence: no scientific chunks were retrieved for this question.",
                citations=[], source_article_ids=[], chunk_ids=[], evidence_count=0,
                insufficient_evidence=True, graph_expansion_status=expansion_status, subqueries=subqueries,
                retrieval=retrieval_view.model_copy(
                    update={"final_ranked_chunks": [], "chunk_ids": [], "source_article_ids": []}
                ),
            )

        with measure("evidence_construction"):
            prompt = build_evidence_prompt(question, evidence_chunks)
        messages = [LLMMessage(role="system", content=SYSTEM_PROMPT), LLMMessage(role="user", content=prompt)]
        add_detail("llm_prompt_chars", sum(len(m.content) for m in messages))
        add_detail("llm_evidence_chars", sum(len(c.text.strip()) for c in evidence_chunks))

        try:
            with measure("llm_generation"):
                resp = await self.provider.generate(messages, model=None, temperature=0.0)
        except Exception as exc:
            from app.core.exceptions import LLMProviderError
            raise LLMProviderError("Grounded generation failed", detail=str(exc)) from exc

        add_detail("llm_output_chars", len(resp.text or ""))
        add_detail("llm_prompt_tokens", resp.prompt_tokens)
        add_detail("llm_completion_tokens", resp.completion_tokens)
        add_detail("llm_finish_reason", resp.finish_reason)
        add_detail("llm_model", resp.model)
        add_detail("llm_provider", resp.provider)

        with measure("citation_verification"):
            answer_text = sanitize_citations(resp.text.strip(), evidence_chunks)
            citations = extract_citations(answer_text, evidence_chunks)
        add_detail("verified_citations", len(citations))
        insufficient = _detect_insufficient(answer_text) or not evidence_chunks
        return GenerationResponse(
            question=question,
            answer=answer_text,
            citations=citations,
            source_article_ids=sorted({c.article_id for c in evidence_chunks if c.article_id}),
            chunk_ids=[c.chunk_id for c in evidence_chunks],
            evidence_count=len(evidence_chunks),
            insufficient_evidence=insufficient,
            model=resp.model, provider=resp.provider,
            graph_expansion_status=expansion_status, subqueries=subqueries,
            retrieval=retrieval_view.model_copy(update={
                "final_ranked_chunks": chunks[: max(top_k, 10)],
                "chunk_ids": [c.chunk_id for c in chunks[: max(top_k, 10)]],
                "source_article_ids": sorted({c.article_id for c in chunks[: max(top_k, 10)] if c.article_id}),
            }),
        )


def _embedding_loaded_at_start() -> bool:
    try:
        from app.services.embedding_service import embedding_service

        return embedding_service.is_loaded()
    except Exception:  # noqa: BLE001 - timing metadata must never affect answering
        return False


def _merge_dedup(lists) -> list:
    seen: set[str] = set()
    out = []
    for lst in lists:
        for c in lst:
            if c.chunk_id in seen:
                continue
            seen.add(c.chunk_id)
            out.append(c)
    out.sort(key=lambda c: (c.final_score if c.final_score is not None else c.score), reverse=True)
    return out


def _detect_insufficient(answer: str) -> bool:
    a = answer.lower()
    return any(p in a for p in ("insufficient", "not enough evidence", "no evidence", "cannot answer", "can't answer",
                                "do not contain", "not provided", "unable to answer"))

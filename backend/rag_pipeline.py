"""rag_pipeline.py — Phase 3 deliverable.

Exposes retrieval + grounded generation. `retrieve(query, top_k=5, expand_graph=True)`.

Example:
    from rag_pipeline import GraphRAGPipeline
    pipe = GraphRAGPipeline()
    result = pipe.retrieve("What is the role of p53 in cancer?", top_k=5, expand_graph=True)
    answer = await pipe.answer("What is the role of p53 in cancer?")
"""

from __future__ import annotations

from app.models.generation import GenerationResponse
from app.models.retrieval import RetrievalResponse
from app.repositories.neo4j_repository import Neo4jRepository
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
        self.repo = repo or Neo4jRepository()
        self.retrieval = RetrievalService(self.repo)
        self.provider = provider or get_llm_provider()
        self.decomposer = QueryDecompositionService(self.provider)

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
        from app.providers.llm.base import LLMMessage

        question = question.strip()
        subqueries: list[str] | None = None
        retrieval_view: RetrievalResponse

        if decompose:
            d = await self.decomposer.decompose(question)
            if d["complex"] and d["subquestions"]:
                subqueries = d["subquestions"]
                responses = [self.retrieve(q, top_k=top_k, expand_graph=expand_graph) for q in d["subquestions"]]
                responses.append(self.retrieve(d["original_question"], top_k=top_k, expand_graph=expand_graph))
                chunks = _merge_dedup([r.final_ranked_chunks for r in responses])
                expansion_status = responses[0].graph_expansion_status
                original = responses[-1]
                retrieval_view = original.model_copy(update={"query": question, "final_ranked_chunks": chunks[: max(top_k, 10)]})
            else:
                r = self.retrieve(question, top_k=top_k, expand_graph=expand_graph)
                chunks = r.final_ranked_chunks
                expansion_status = r.graph_expansion_status
                retrieval_view = r
        else:
            r = self.retrieve(question, top_k=top_k, expand_graph=expand_graph)
            chunks = r.final_ranked_chunks
            expansion_status = r.graph_expansion_status
            retrieval_view = r

        if graph_rerank and chunks:
            from app.services.graph_reranking_service import GraphRerankingService
            chunks = GraphRerankingService(self.repo).rerank(chunks)

        evidence_chunks = chunks[: max(1, top_k)]  # ground on top evidence; no noise flooding
        prompt = build_evidence_prompt(question, evidence_chunks)
        messages = [LLMMessage(role="system", content=SYSTEM_PROMPT), LLMMessage(role="user", content=prompt)]

        if not evidence_chunks:
            return GenerationResponse(
                question=question,
                answer="Insufficient evidence: no scientific chunks were retrieved for this question.",
                citations=[], source_article_ids=[], chunk_ids=[], evidence_count=0,
                insufficient_evidence=True, graph_expansion_status=expansion_status, subqueries=subqueries,
                retrieval=retrieval_view.model_copy(update={"final_ranked_chunks": [], "chunk_ids": [], "source_article_ids": []}),
            )

        try:
            resp = await self.provider.generate(messages, model=None, temperature=0.0)
        except Exception as exc:
            from app.core.exceptions import LLMProviderError
            raise LLMProviderError("Grounded generation failed", detail=str(exc)) from exc

        answer_text = sanitize_citations(resp.text.strip(), evidence_chunks)
        insufficient = _detect_insufficient(answer_text) or not evidence_chunks
        citations = extract_citations(answer_text, evidence_chunks)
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

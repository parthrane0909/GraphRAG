"""Generation + query decomposition API."""

from __future__ import annotations

from fastapi import APIRouter

from app.models.generation import GenerationResponse
from app.schemas.requests import GenerationAnswerRequest, QueryDecomposeRequest
from app.services.query_decomposition_service import QueryDecompositionService
from rag_pipeline import GraphRAGPipeline

router = APIRouter()


@router.post("/generation/answer", response_model=GenerationResponse)
async def generation_answer(req: GenerationAnswerRequest) -> GenerationResponse:
    pipe = GraphRAGPipeline()
    try:
        return await pipe.answer(req.question, top_k=req.top_k, expand_graph=req.expand_graph,
                                 decompose=req.decompose, graph_rerank=req.graph_rerank)
    finally:
        pipe.repo.close()


@router.post("/query/decompose")
async def query_decompose(req: QueryDecomposeRequest) -> dict:
    svc = QueryDecompositionService()
    return await svc.decompose(req.question, force=req.force)

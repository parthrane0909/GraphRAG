"""Retrieval API."""

from __future__ import annotations

from fastapi import APIRouter

from app.models.retrieval import RetrievalResponse
from app.schemas.requests import RetrievalQueryRequest
from app.services.retrieval_service import RetrievalService

router = APIRouter()


@router.post("/retrieval/query", response_model=RetrievalResponse)
async def retrieval_query(req: RetrievalQueryRequest) -> RetrievalResponse:
    svc = RetrievalService()
    try:
        return svc.retrieve(req.query, top_k=req.top_k, expand_graph=req.expand_graph,
                            alpha=req.alpha, beta=req.beta)
    finally:
        svc.repo.close()

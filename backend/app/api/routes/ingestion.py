"""Ingestion API: dataset prepare + graph ingest."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.requests import DatasetPrepareRequest, GraphIngestRequest
from app.services.dataset_service import DatasetService
from app.services.graph_service import GraphService

router = APIRouter()


@router.post("/datasets/prepare")
async def datasets_prepare(req: DatasetPrepareRequest) -> dict[str, object]:
    svc = DatasetService()
    articles, matching, audit = svc.prepare(sample_size=req.sample_size, seed=req.seed)
    return {"status": "ok", "selected_abstract_count": len(articles),
            "matching_qa_record_count": len(matching), "audit": audit.to_dict()}


@router.post("/graph/ingest")
async def graph_ingest(req: GraphIngestRequest) -> dict[str, object]:
    s = get_settings()
    g = GraphService()
    try:
        if not g.repo.verify_connectivity():
            return {"status": "error", "message": "Neo4j unreachable"}
        if req.reset:
            g.clear_graph()
        g.init_schema()
        # delegate to script-style ingestion is handled by build_graph; here ensure schema + report
        return {"status": "schema_ready", "chunks_name": req.chunks_name,
                "hint": "run backend/scripts/build_graph.py for full ingestion",
                "stats": g.stats()}
    finally:
        g.repo.close()

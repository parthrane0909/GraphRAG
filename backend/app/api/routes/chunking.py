"""Chunking API."""

from __future__ import annotations

import json

from fastapi import APIRouter, Query

from app.core.config import get_settings
from app.schemas.requests import ChunkingRunRequest
from app.schemas.responses import ChunkListResponse, ChunkSummary

router = APIRouter()


@router.post("/chunking/run")
async def chunking_run(req: ChunkingRunRequest) -> dict[str, object]:
    """Run chunking. (Heavy; in a full deployment this would be a background job — see notes.)"""
    from app.models.article import Article
    from app.services.chunking_service import ChunkingService

    s = get_settings()
    svc = ChunkingService()
    cfg = svc.config_from_settings()
    cfg.semantic_clusterer = req.clusterer
    if req.n_clusters is not None:
        cfg.semantic_n_clusters = req.n_clusters

    src = s.data_dir / "processed" / "selected_abstracts.jsonl"
    articles: list[Article] = []
    if src.exists():
        with src.open(encoding="utf-8") as f:
            articles = [Article(**json.loads(line)) for line in f if line.strip()]
    if req.sample_size:
        articles = articles[: req.sample_size]
    if not articles:
        return {"status": "no_articles", "message": "run datasets/prepare first", "counts": {}}

    strategies = ["fixed_token", "sentence", "semantic"] if req.strategy == "all" else [req.strategy]
    counts: dict[str, int] = {}
    out_dir = s.chunk_output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    for strat in strategies:
        chunks = svc.chunk_articles(articles, strat, cfg)
        counts[strat] = len(chunks)
        with (out_dir / f"{strat}.jsonl").open("w", encoding="utf-8") as f:
            for c in chunks:
                f.write(json.dumps(c.required(), ensure_ascii=False) + "\n")
    return {"status": "ok", "counts": counts}


@router.get("/chunks", response_model=ChunkListResponse)
async def list_chunks(
    strategy: str | None = Query(None),
    article_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> ChunkListResponse:
    s = get_settings()
    items: list[ChunkSummary] = []
    sources = [f"{strategy}.jsonl"] if strategy else ["fixed_token.jsonl", "sentence.jsonl", "semantic.jsonl"]
    for name in sources:
        path = s.chunk_output_dir / name
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if article_id and obj.get("article_id") != article_id:
                    continue
                items.append(ChunkSummary(chunk_id=obj["chunk_id"], article_id=obj["article_id"],
                                          strategy=obj["strategy"], text=obj["text"]))
    total = len(items)
    return ChunkListResponse(total=total, items=items[offset : offset + limit])

"""Evaluation API."""

from __future__ import annotations

import json

from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.requests import EvaluationRunRequest

router = APIRouter()


@router.post("/evaluation/run")
async def evaluation_run(req: EvaluationRunRequest) -> dict[str, object]:
    """Run Phase-4 evaluation (delegates to evaluation service)."""
    from scripts.evaluate import run_eval

    class _Args:
        matching = None
        limit = req.limit
        baseline = req.baseline
        baseline_disable_expand = req.baseline_disable_expand
        skip_bertscore = req.skip_bertscore

    report = await run_eval(_Args())
    return {"status": "ok", "aggregate": report["aggregate"], "n": report["evaluation_config"]["n_questions_actual"]}


@router.get("/evaluation/results")
async def evaluation_results() -> dict[str, object]:
    s = get_settings()
    out_dir = s.eval_output_dir
    artifacts = {}
    if out_dir.exists():
        for p in sorted(out_dir.glob("*.json")):
            try:
                artifacts[p.name] = json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                artifacts[p.name] = None
    return {"artifacts": artifacts}

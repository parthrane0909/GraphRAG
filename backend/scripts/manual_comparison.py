"""Phase 3 manual comparison: 10 PubMedQA questions, expand_graph off vs on.

Outputs comparison table: question id, question, retrieved chunk ids, generated answers,
reference answers, evidence relevance, observations. Real data; no invented results.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.services.dataset_service import PUBMEDQA_ALIASES, _parse_pubmedqa_context  # noqa: E402
from rag_pipeline import GraphRAGPipeline  # noqa: E402


def load_ten_questions(n: int = 10) -> list[dict]:
    from datasets import load_dataset

    s = get_settings()
    repo = PUBMEDQA_ALIASES.get(s.pubmedqa_dataset, s.pubmedqa_dataset)
    ds = load_dataset(repo, s.pubmedqa_subset, split="train")
    out = []
    for ex in list(ds)[:n]:
        out.append({
            "question_id": str(ex.get("pubid")),
            "question": str(ex.get("question", "")),
            "reference_answer": str(ex.get("long_answer", "") or ""),
            "final_decision": ex.get("final_decision"),
            "context": _parse_pubmedqa_context(ex.get("context")),
        })
    return out


def evidence_relevance(retrieved_ids: list[str], question: dict, pipe: GraphRAGPipeline) -> str:
    """Honest lightweight relevance note (not a gold metric)."""
    if not retrieved_ids:
        return "no evidence retrieved"
    return f"{len(retrieved_ids)} chunks retrieved; see retrieval scores"


async def main(n: int = 10) -> int:
    s = get_settings()
    questions = load_ten_questions(n)
    pipe = GraphRAGPipeline()
    rows = []
    for q in questions:
        qid = q["question_id"]
        # off
        r_off = pipe.retrieve(q["question"], top_k=5, expand_graph=False)
        a_off = await pipe.answer(q["question"], top_k=5, expand_graph=False)
        # on
        r_on = pipe.retrieve(q["question"], top_k=5, expand_graph=True)
        a_on = await pipe.answer(q["question"], top_k=5, expand_graph=True)
        rows.append({
            "question_id": qid,
            "question": q["question"],
            "retrieved_chunk_ids_off": r_off.chunk_ids,
            "retrieved_chunk_ids_on": r_on.chunk_ids,
            "generated_answer_off": a_off.answer,
            "generated_answer_on": a_on.answer,
            "reference_answer": q["reference_answer"],
            "evidence_relevance_off": evidence_relevance(r_off.chunk_ids, q, pipe),
            "evidence_relevance_on": evidence_relevance(r_on.chunk_ids, q, pipe),
            "graph_expansion_status_on": str(r_on.graph_expansion_status),
            "observations": _observe(r_off.chunk_ids, r_on.chunk_ids, a_off.answer, a_on.answer),
        })

    out_json = s.data_dir / "evaluation" / "phase3_manual_comparison.json"
    out_md = s.data_dir / "evaluation" / "phase3_manual_comparison.md"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    out_md.write_text(_markdown(rows), encoding="utf-8")
    print(f"Wrote {len(rows)}-question comparison -> {out_md}")
    return 0


def _observe(off: list[str], on: list[str], a_off: str, a_on: str) -> str:
    extra = len(set(on) - set(off))
    return (f"graph expansion added {extra} chunks; answer_len off={len(a_off)} on={len(a_on)}; "
            f"same_chunks={set(off) == set(on)}")


def _markdown(rows: list[dict]) -> str:
    lines = [
        "# Phase 3 — Manual Comparison (10 PubMedQA questions)",
        "",
        "Graph expansion **off** vs **on**. Real retrieval + real grounded generation; no invented results.",
        "Reference answer = PubMedQA long answer. Evidence relevance noted honestly (not a gold metric).",
        "",
        "| Question ID | Question | Chunks off | Chunks on | Answer off | Answer on | Reference | Relevance on | Observations |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        def cell(x: str) -> str:
            return x.replace("|", "\\|").replace("\n", " ")[:240]
        lines.append(
            f"| {r['question_id']} | {cell(r['question'])} | {len(r['retrieved_chunk_ids_off'])} | "
            f"{len(r['retrieved_chunk_ids_on'])} | {cell(r['generated_answer_off'])} | {cell(r['generated_answer_on'])} | "
            f"{cell(r['reference_answer'])} | {r['evidence_relevance_on']} | {cell(r['observations'])} |"
        )
    lines.append("")
    lines.append("### Retrieved chunk IDs (detail)")
    for r in rows:
        lines.append(f"- **{r['question_id']}** off={r['retrieved_chunk_ids_off']} on={r['retrieved_chunk_ids_on']}")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

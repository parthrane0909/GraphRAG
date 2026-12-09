"""Evaluation — actual saved + optional explicitly-run reports; unavailable is not zero."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import streamlit as st

from streamlit_app.components.illustrations import render_illustration
from streamlit_app.components.metrics import render_available_metrics
from streamlit_app.components.navigation import page_header, section_header
from streamlit_app.config import evaluation_output_dir, read_json


def render() -> None:
    page_header(
        "Scientific Evaluation",
        "Understand how the retrieval and generation system performs against available reference data.",
        eyebrow="Evaluation · Quantitative evaluation",
    )
    st.caption("Evaluation artifacts only; no metrics are invented. Real Recall@5, Recall@10, MRR, ROUGE-L, BERTScore + per-question + aggregate + phase + baseline + matching limitations.")
    render_illustration("evaluation", class_name="evaluation-art")

    output_dir = evaluation_output_dir()
    saved = read_json(output_dir / "evaluation_report.json", None)
    st.session_state.setdefault("current_evaluation_report", None)
    st.session_state.setdefault("current_evaluation_is_saved", False)

    section_header("Saved evaluation artifacts", "Only real generated artifacts; missing results are not replaced by zero.")
    if output_dir.exists():
        artifacts = sorted(output_dir.glob("*.json"))
    else:
        artifacts = []
    artifact_rows = [{"file": p.name, "size_bytes": p.stat().st_size, "location": str(p)} for p in artifacts]
    if artifact_rows:
        st.dataframe(artifact_rows, width="stretch", hide_index=True)
    else:
        st.info(f"No evaluation JSON artifacts in `{output_dir}`. No metric placeholders are treated as results.")

    choice_options = ["Saved evaluation_report.json", "Current explicit run (not auto-saved)"]
    choice = st.radio("Report source", choice_options, key="evaluation_source", horizontal=True)
    current = st.session_state.get("current_evaluation_report")
    report = current if choice.startswith("Current") and current else saved

    _render_report(report)

    section_header("Run evaluation explicitly", "Optional real evaluation; matching + baseline + provider + generated-artifact prerequisites still apply.")
    st.warning(
        "No evaluation starts automatically. Matching PubMedQA availability + article-level gold + baseline graph prerequisites still apply. No metrics are synthesized."
    )
    with st.expander("Evaluation run options", expanded=False):
        limit = st.number_input(
            "Question limit (0 = no explicit truncation)",
            min_value=0,
            value=0,
            step=1,
            key="eval_limit",
            help="Existing `run_eval` uses `if args.limit`, so 0 means no truncation.",
        )
        baseline = st.selectbox(
            "Baseline",
            [None, "fixed_token"],
            format_func=lambda x: x or "None — primary evaluation",
            key="eval_baseline",
        )
        baseline_disable_expand = st.checkbox("Disable graph expansion", value=False, key="eval_disable_expand")
        skip_bertscore = st.checkbox("Skip BERTScore", value=False, key="eval_skip_bertscore")
    if st.button("Run evaluation", key="eval_run", type="primary"):
        try:
            with st.spinner("Running actual matching retrieval + generation + evaluation metrics…"):
                result = _run_evaluation(
                    limit=int(limit),
                    baseline=baseline,
                    baseline_disable_expand=baseline_disable_expand,
                    skip_bertscore=skip_bertscore,
                )
            st.session_state["current_evaluation_report"] = result
            st.session_state["current_evaluation_is_saved"] = False
            st.session_state["evaluation_source"] = "Current explicit run (not auto-saved)"
            st.rerun()
        except Exception as exc:  # noqa: BLE001
            st.error(
                f"Evaluation failed: {exc.__class__.__name__}. No results were fabricated; inspect logs + matching + graph + provider."
            )

    section_header("Matching + evidence limitations", "Strict matching, article-level gold, PubMedQA availability, source metadata, and honest n=0.")
    st.info(
        "Original project Phase-4 strict matching can produce **n=0** and ~200 matching is blocked when scientific_papers has no PubMed IDs + reproducible random 5,000-sample has no matching PubMedQA IDs. "
        "Source title/date/PMID aren't invented; matching machinery + real matching scenario were tested. Gold relevance is **article-level**, not manually verified chunk-level relevance. "
        "Unavailable metrics remain `—`, not zero. No improvement percentages are invented."
    )


def _render_report(report: dict[str, Any] | None) -> None:
    section_header("Aggregate + per-question results", "Real saved or current outputs; unavailable metrics remain —, not fabricated zeros.")
    if not report:
        st.info("No evaluation report selected. Aggregate metrics and per-question results are unavailable.")
        return

    aggregate_raw = report.get("aggregate")
    aggregate: dict[str, Any] = aggregate_raw if isinstance(aggregate_raw, dict) else {}
    n = int(aggregate.get("n", 0) or 0) if aggregate else 0
    render_available_metrics(aggregate, n=n)
    if n == 0:
        st.warning(
            "**n=0**: no matching evaluation questions. Recall, MRR, ROUGE-L, BERTScore, and other aggregate metrics are unavailable—not zero benchmark results."
        )

    with st.expander("Evaluation configuration", expanded=True):
        st.json(report.get("evaluation_config", {"status": "unavailable"}))
    with st.expander("Gold mapping", expanded=False):
        st.json(report.get("gold_mapping", {"status": "unavailable"}))
    if report.get("limitations"):
        st.markdown("### Limitations")
        for limitation in report["limitations"]:
            st.caption(f"• {limitation}")

    per_question = report.get("per_question") or []
    if per_question:
        table = [_flatten_per_question(q) for q in per_question]
        st.dataframe(table, width="stretch", hide_index=True)
        for i, q in enumerate(per_question):
            with st.expander(str(q.get("question_id") or f"Question {i + 1}")):
                st.markdown(
                    f"**Question ID:** `{q.get('question_id', 'unavailable')}`  \n**Gold article:** `{q.get('gold_article_id', 'unavailable')}`"
                )
                if q.get("question"):
                    st.markdown("**Question**")
                    st.write(q["question"])
                # Per-question generated + reference answers are real saved content, no inference.
                if q.get("generated_answer"):
                    st.markdown("**Generated answer**")
                    st.write(q["generated_answer"])
                if q.get("reference_answer"):
                    st.markdown("**Reference answer**")
                    st.write(q["reference_answer"])
                st.json({k: v for k, v in q.items() if k not in {"generated_answer", "reference_answer"}})
    else:
        st.info("No per-question evaluation rows.")

    _render_phase_comparison()
    _render_baseline(report)


def _render_phase_comparison() -> None:
    section_header("Phase comparison — graph expansion off vs on", "Real Phase-3 artifacts; no synthetic comparison.")
    from streamlit_app.config import evaluation_output_dir

    p = evaluation_output_dir() / "phase3_manual_comparison.json"
    phase3 = read_json(p, None)
    if not phase3:
        st.info("No `phase3_manual_comparison.json`. Run `scripts/manual_comparison.py`; no synthetic comparison.")
        return
    rows = []
    for r in phase3:
        rows.append(
            {
                "question_id": r.get("question_id"),
                "question": r.get("question"),
                "off_count": len(r.get("retrieved_chunk_ids_off") or []),
                "on_count": len(r.get("retrieved_chunk_ids_on") or []),
                "same_chunks": set(r.get("retrieved_chunk_ids_off") or [])
                == set(r.get("retrieved_chunk_ids_on") or []),
                "observations": r.get("observations"),
            }
        )
    st.dataframe(rows, width="stretch", hide_index=True)
    for i, r in enumerate(phase3):
        with st.expander(str(r.get("question") or r.get("question_id") or i + 1)):
            st.markdown("**Retrieved chunk IDs off:**")
            st.json(r.get("retrieved_chunk_ids_off") or [])
            st.markdown("**Retrieved chunk IDs on:**")
            st.json(r.get("retrieved_chunk_ids_on") or [])
            st.markdown("**Generated answer off:**")
            st.write(r.get("generated_answer_off") or "Unavailable")
            st.markdown("**Generated answer on:**")
            st.write(r.get("generated_answer_on") or "Unavailable")
            st.markdown("**Reference answer:**")
            st.write(r.get("reference_answer") or "Unavailable")
            st.markdown("**Evidence relevance off:**")
            st.write(r.get("evidence_relevance_off") or "Unavailable")
            st.markdown("**Evidence relevance on:**")
            st.write(r.get("evidence_relevance_on") or "Unavailable")
    md = p.with_suffix(".md")
    if md.exists():
        with st.expander("Saved Phase-3 Markdown", expanded=False):
            st.markdown(md.read_text(encoding="utf-8"))


def _render_baseline(report: dict[str, Any]) -> None:
    section_header("Optional fixed-chunk baseline", "Separate fixed_token artifacts and matching questions are required; no invented improvement percentages.")
    output_dir = evaluation_output_dir()
    baseline_path = output_dir / "evaluation_report_fixed_token.json"
    baseline = read_json(baseline_path, None)
    if baseline:
        _render_aggregate_comparison(report, baseline)
    elif report.get("baseline") or report.get("evaluation_config", {}).get("baseline") == "fixed_token":
        st.info("Baseline run recorded but no separate baseline artifact loaded. No baseline metric is inferred.")
    else:
        st.info(
            "No baseline comparison. `fixed_token` baseline can run with `scripts/evaluate.py --baseline fixed_token`, "
            "requires fixed-token chunks inserted + matching + consistent references + explicit output. No invented improvement percentages."
        )


def _render_aggregate_comparison(primary: dict[str, Any], baseline: dict[str, Any]) -> None:
    keys = ["Recall@5", "Recall@10", "MRR", "ROUGE-L", "BERTScore"]
    a = primary.get("aggregate") or {}
    b = baseline.get("aggregate") or {}
    rows = [
        {"metric": k, "primary": a.get(k), "fixed_token_baseline": b.get(k), "same_questions_required": True}
        for k in keys
    ]
    st.dataframe(rows, width="stretch", hide_index=True)


def _flatten_per_question(q: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "question_id",
        "gold_article_id",
        "n_gold_chunks",
        "n_retrieved",
        "recall_at_5",
        "recall_at_10",
        "reciprocal_rank",
        "rouge_l",
        "bert_score",
        "recall_at_5",
        "recall_at_10",
    ]
    return {k: q.get(k) for k in dict.fromkeys(keys)}


def _run_evaluation(
    *, limit: int, baseline: str | None, baseline_disable_expand: bool, skip_bertscore: bool
) -> dict[str, Any]:
    from scripts.evaluate import run_eval

    args = SimpleNamespace(
        matching=None,
        limit=limit if limit > 0 else None,
        baseline=baseline,
        baseline_disable_expand=baseline_disable_expand,
        skip_bertscore=skip_bertscore,
    )
    # No repo/provider replacement; run_eval constructs real GraphRAGPipeline.
    return asyncio.run(run_eval(args))

"""Answer + retrieval rendering for Streamlit; no retrieval/citation reimplementation."""

from __future__ import annotations

import streamlit as st

from app.models.generation import GenerationResponse
from streamlit_app.components.citations import render_citations, render_source_articles
from streamlit_app.components.evidence import render_evidence, render_retrieval_details


def render_answer(result: GenerationResponse) -> None:
    st.markdown('<div class="graphrag-answer-marker"></div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("### Source-grounded answer")
        if result.insufficient_evidence:
            st.warning("Insufficient evidence — answer flagged. No unsupported scientific claim is added.")
        if result.answer:
            st.markdown(result.answer)
        else:
            st.info("No answer was returned.")

        meta = [f"**{result.evidence_count}** evidence chunks"]
        if result.model:
            meta.append(f"model `{result.model}`")
        if result.provider:
            meta.append(f"provider `{result.provider}`")
        st.caption(" · ".join(meta))

    if result.subqueries:
        with st.expander("Query decomposition — subquestions", expanded=False):
            for i, subquery in enumerate(result.subqueries, 1):
                st.markdown(f"{i}. {subquery}")

    render_citations(result.citations)
    render_source_articles(result.source_article_ids)

    if result.retrieval:
        render_evidence(result.retrieval.final_ranked_chunks)
        with st.expander("Retrieval diagnostics", expanded=False):
            render_retrieval_details(result.retrieval)
            _render_timing(result.timing)
        with st.expander("Graph connections", expanded=False):
            _render_graph(result.retrieval)
    else:
        st.info("No retrieval details were returned.")


def _render_timing(timing: dict | None) -> None:
    st.markdown("**Monotonic per-phase timing (seconds)**")
    if not timing:
        st.info("No per-phase timing was returned.")
        return
    phase_timings = timing.get("phase_timings") or timing.get("timing") or {}
    required = list(timing.get("phases") or [])
    if not required:
        required = [
            "resource_init",
            "embedding_init",
            "query_embedding",
            "vector_search",
            "graph_expansion",
            "query_decomposition",
            "centrality_reranking",
            "evidence_construction",
            "llm_generation",
            "citation_verification",
            "total_request",
        ]
    rows = [
        {"phase": phase, "seconds": phase_timings.get(phase, 0.0), "calls": (timing.get("counts") or {}).get(phase, 0)}
        for phase in required
    ]
    st.dataframe(rows, width="stretch", hide_index=True)
    details = timing.get("details") or {}
    safe_details = {
        k: v
        for k, v in details.items()
        if k not in {"prompt", "answer", "question", "api_key", "password", "secret", "token"}
    }
    if safe_details:
        st.caption("Counts + provider-reported sizes; no prompts, answers, secrets or scientific content logged.")
        st.json(safe_details)


def _render_graph(retrieval) -> None:
    if not retrieval.final_ranked_chunks:
        st.info("No retrieval chunks available for graph context.")
        return
    from streamlit_app.components.graph_visualization import render_graph
    from streamlit_app.services.graph_service import graph_from_retrieval

    nodes, edges = graph_from_retrieval(retrieval.final_ranked_chunks)
    render_graph(
        nodes,
        edges,
        key="ask_retrieval_graph",
        highlighted_chunks=[c.chunk_id for c in retrieval.initial_vector_results],
        expanded_chunks=[c.chunk_id for c in retrieval.graph_expanded_results],
        height=430,
    )

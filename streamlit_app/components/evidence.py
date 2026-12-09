"""Retrieved evidence + score + expansion rendering."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.models.retrieval import RetrievalResponse, RetrievedChunk


def render_retrieval_details(retrieval: RetrievalResponse) -> None:
    st.markdown("### Retrieval information")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Initial vector", len(retrieval.initial_vector_results))
    c2.metric("Graph-expanded", len(retrieval.graph_expanded_results))
    c3.metric("Final ranked", len(retrieval.final_ranked_chunks))
    c4.metric(
        "Evidence used",
        min(len(retrieval.final_ranked_chunks), max(1, retrieval.top_k)) if retrieval.final_ranked_chunks else 0,
    )
    st.caption(
        f"top_k={retrieval.top_k} · expand_graph={retrieval.expand_graph} · "
        f"α={retrieval.alpha} · β={retrieval.beta} · query={retrieval.query}"
    )
    st.caption(f"Graph expansion status: **{retrieval.graph_expansion_status.value}**")
    if retrieval.graph_expansion_status.value == "FAILED":
        st.warning(
            "Graph expansion failed; available vector results were preserved. This is not successful graph-enhanced retrieval."
        )
    if retrieval.graph_expansion_error:
        st.error(f"Graph expansion error: {retrieval.graph_expansion_error}")


def render_evidence(chunks: list[RetrievedChunk]) -> None:
    st.markdown("### Retrieved scientific evidence")
    if not chunks:
        st.info("No scientific chunks were retrieved. No sources are invented.")
        return

    table = pd.DataFrame([_chunk_row(c) for c in chunks])
    st.dataframe(
        table,
        width="stretch",
        hide_index=True,
        column_config={
            "similarity_score": st.column_config.NumberColumn("Vector V", format="%.4f"),
            "graph_relevance": st.column_config.NumberColumn("Graph G", format="%.4f"),
            "score": st.column_config.NumberColumn("Score S", format="%.4f"),
            "final_score": st.column_config.NumberColumn("Centrality S_final", format="%.4f"),
            "centrality": st.column_config.NumberColumn("C", format="%.4f"),
            "text": st.column_config.TextColumn("Evidence excerpt", width="large"),
        },
    )

    for i, c in enumerate(chunks, 1):
        title = f"{i}. {c.chunk_id} · S={c.score:.4f}"
        with st.expander(title, expanded=i == 1):
            st.markdown(f"**Article:** `{c.article_id}`  \n**Chunk:** `{c.chunk_id}`")
            if c.article_title:
                st.markdown(f"**Source title:** {c.article_title}")
            if c.article_pub_date:
                st.markdown(f"**Publication date:** {c.article_pub_date}")
            st.write(c.text)
            st.markdown(
                f"**V** `{c.similarity_score:.6f}` · **G** `{c.graph_relevance:.6f}` · "
                f"**S** `{c.score:.6f}` · **d** `{c.graph_distance if c.graph_distance is not None else '—'}` · "
                f"**source** `{c.source}`"
            )
            if c.centrality is not None:
                st.markdown(f"**Normalized centrality C:** `{c.centrality:.6f}`")
            if c.final_score is not None:
                st.markdown(f"**S_final:** `{c.final_score:.6f}`")


def _chunk_row(c: RetrievedChunk) -> dict[str, object]:
    return {
        "chunk_id": c.chunk_id,
        "article_id": c.article_id,
        "article_title": c.article_title or "",
        "similarity_score": c.similarity_score,
        "graph_relevance": c.graph_relevance,
        "graph_distance": c.graph_distance,
        "score": c.score,
        "source": c.source,
        "centrality": c.centrality,
        "final_score": c.final_score,
        "text": c.text,
    }

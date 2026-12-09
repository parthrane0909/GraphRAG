"""Citation + source rendering. Only render citations returned by verified backend."""

from __future__ import annotations

import streamlit as st

from app.models.generation import AnswerCitation


def render_citations(citations: list[AnswerCitation]) -> None:
    st.markdown("### Verified citations")
    if not citations:
        st.info(
            "No explicit verified citations were returned. Source/chunk IDs and evidence may still be shown; "
            "insufficient evidence is not converted into a source."
        )
        return
    for i, citation in enumerate(citations, 1):
        key = f"[{citation.article_id}::{citation.chunk_id}]"
        with st.expander(key, expanded=i == 1):
            st.code(key, language=None)
            st.caption(f"Article ID: {citation.article_id} · Chunk ID: {citation.chunk_id}")
            if citation.article_id:
                st.markdown(f"**Article:** `{citation.article_id}`")
            if citation.chunk_id:
                st.markdown(f"**Chunk:** `{citation.chunk_id}`")
            if citation.score is not None:
                st.metric("Retrieval score", f"{citation.score:.4f}")
            if citation.quote:
                st.markdown("**Evidence excerpt**")
                st.write(citation.quote)


def render_source_articles(article_ids: list[str]) -> None:
    st.markdown("### Supporting articles / source identifiers")
    if not article_ids:
        st.info("No source article identifiers were returned.")
        return
    for article_id in article_ids:
        st.markdown(f"- `{article_id}`")

"""Dataset Explorer — real generated articles/chunks + actual Neo4j article/chunk relationships."""

from __future__ import annotations

from typing import Any

import streamlit as st

from streamlit_app.components.illustrations import render_illustration
from streamlit_app.components.navigation import page_header, section_header
from streamlit_app.config import processed_dir, read_json, read_jsonl
from streamlit_app.services.graph_service import relationships, search_chunks

STRATEGIES = ("fixed_token", "sentence", "semantic")


def render() -> None:
    page_header(
        "Research Library",
        "Browse the scientific articles, extracted text chunks and evidence stored in the knowledge base.",
        eyebrow="Dataset Explorer · Dataset & Chunking",
    )
    st.caption("Browse actual dataset artifacts, article + chunk metadata, available metadata, provenance + matching evaluation + Neo4j relationships. Missing metadata remains unavailable.")
    render_illustration("library", class_name="library-art")

    processed = processed_dir()
    audit = read_json(processed / "dataset_audit.json", {})
    config = read_json(processed / "dataset_config.json", {})
    articles = read_jsonl(processed / "selected_abstracts.jsonl")
    matching = read_jsonl(processed / "matching_pubmedqa.jsonl")

    section_header("Dataset information", "Real source, matching, audit, versioning and provenance; missing PubMed IDs/titles/dates remain unavailable.")
    if audit:
        keys = [
            "total_source_records",
            "selected_abstract_count",
            "matching_qa_record_count",
            "missing_article_identifiers",
            "missing_metadata",
            "usable_evaluation_records",
            "random_seed",
            "resolved_scientific_dataset",
            "scientific_fallback_used",
            "pubmedqa_dataset",
            "pubmedqa_subset",
            "pubmedqa_total_records",
        ]
        summary = {k: audit.get(k, "unavailable") for k in keys}
        st.json(summary)
        with st.expander("Complete dataset audit", expanded=False):
            st.json(audit)
    else:
        st.info(
            "No `dataset_audit.json`. Run `scripts/prepare_dataset.py` explicitly. No dataset records or statistics are invented."
        )
    if config:
        with st.expander("Dataset processing configuration", expanded=False):
            st.json(config)
    st.caption(
        "Available scientific-papers/PubMedQA processing + safe matching details come only from generated artifacts. Source documented limitations apply; no PMID/title/date are synthesized."
    )

    section_header("Article browsing", "Real PubMed abstracts + available metadata. Search, filter, paginate; no invented titles, PMIDs or publication dates.")
    if not articles:
        st.info("No `selected_abstracts.jsonl`. No article records are shown.")
    else:
        query = st.text_input(
            "Search articles",
            key="dataset_article_query",
            placeholder="Search title, article ID, abstract, source, PMID…",
        )
        article_id_filter = st.text_input("Article ID filter", key="dataset_article_id_filter", placeholder="pubmed-…")
        offset = st.number_input("Offset", min_value=0, value=0, step=25, key="dataset_article_offset")
        limit = st.number_input("Page size", min_value=1, max_value=200, value=25, step=25, key="dataset_article_limit")
        filtered = _filter_articles(articles, query, article_id_filter)
        page = filtered[int(offset) : int(offset) + int(limit)]
        st.caption(
            f"{len(filtered)} matching real articles; showing {len(page)}; total selected source articles {len(articles)}."
        )
        for article in page:
            title = article.get("title") or article.get("article_id") or "Untitled (source title unavailable)"
            with st.expander(str(title)):
                cols = st.columns(2)
                cols[0].markdown(f"**Article ID:** `{article.get('article_id', 'unavailable')}`")
                cols[0].markdown(f"**PMID:** `{article.get('pmid') or 'unavailable'}`")
                cols[1].markdown(f"**Publication date:** {article.get('pub_date') or 'unavailable'}")
                cols[1].markdown(f"**Title:** {article.get('title') or 'unavailable'}")
                st.markdown(f"**Source:** `{article.get('source_dataset') or 'unavailable'}`")
                st.write(article.get("abstract") or "Abstract unavailable.")
                if article.get("section_names"):
                    st.caption("Sections: " + ", ".join(map(str, article["section_names"][:20])))
                safe_meta = article.get("metadata") if isinstance(article.get("metadata"), dict) else {}
                if safe_meta:
                    st.json(safe_meta)

    section_header("Chunk browsing", "Inspect generated + real Neo4j chunks by scientific content, IDs, article, chunking strategy, filters + pagination.")
    source = st.radio("Chunk source", ["Generated JSONL", "Neo4j"], horizontal=True, key="dataset_chunk_source")
    if source == "Generated JSONL":
        _render_generated_chunks()
    else:
        _render_neo4j_chunks()

    if matching:
        section_header("Matching PubMedQA artifacts", "Only generated matching records; strict matching can honestly produce n=0.")
        q = st.text_input("Search matching questions", key="dataset_matching_query")
        mq = [
            m
            for m in matching
            if not q or q.lower() in (str(m.get("question", "")) + " " + str(m.get("question_id", ""))).lower()
        ]
        st.caption(
            f"{len(mq)} matching records returned from generated matching_pubmedqa.jsonl; no additional matching is performed by this page."
        )
        for i, item in enumerate(mq[:50]):
            with st.expander(str(item.get("question") or item.get("question_id") or f"Question {i + 1}")):
                st.json(item)
    else:
        st.info("No matching PubMedQA JSONL. Missing evaluation records are not replaced with synthetic questions.")

    section_header("Article + chunk relationships", "Actual incident relationships for a real chunk. No synthetic links.")
    chunk_id = st.text_input("Inspect actual chunk_id relationships", key="dataset_relationship_chunk")
    if st.button("Show incident relationships", key="dataset_show_relationships", disabled=not chunk_id.strip()):
        try:
            incident = relationships(chunk_id.strip())
        except Exception as exc:  # noqa: BLE001
            st.error(f"Relationship query failed: {exc.__class__.__name__}. Check Neo4j.")
        else:
            if incident:
                st.dataframe(incident, width="stretch", hide_index=True)
            else:
                st.info("No incident relationships returned for this real chunk ID, or chunk not found.")


def _render_generated_chunks() -> None:
    from streamlit_app.config import chunk_output_dir

    chunk_dir = chunk_output_dir()
    strategy = st.selectbox("Chunking strategy", STRATEGIES, index=2, key="dataset_chunk_strategy")
    query = st.text_input(
        "Search generated chunks", key="dataset_chunk_query", placeholder="Search chunk ID, article ID, text…"
    )
    article_filter = st.text_input("Chunk article ID", key="dataset_chunk_article_filter")
    offset = st.number_input("Chunk offset", min_value=0, value=0, step=50, key="dataset_chunk_offset")
    limit = st.number_input("Chunk page size", min_value=1, max_value=500, value=50, step=50, key="dataset_chunk_limit")
    path = chunk_dir / f"{strategy}.jsonl"
    rows = read_jsonl(path)
    filtered = _filter_chunks(rows, query, article_filter)
    page = filtered[int(offset) : int(offset) + int(limit)]
    provenance_by_id = {p.get("chunk_id"): p for p in read_jsonl(chunk_output_dir() / f"{strategy}.provenance.jsonl")}
    st.caption(f"`{path}` · {len(filtered)} matching chunks; showing {len(page)} of {len(rows)} total.")
    if not rows:
        st.info("No generated chunks for this strategy. Run `scripts/chunker.py`.")
    for c in page:
        _render_chunk(c, strategy=strategy, provenance=provenance_by_id.get(c.get("chunk_id")))


def _render_neo4j_chunks() -> None:
    query = st.text_input("Search Neo4j chunks", key="dataset_db_chunk_query")
    article_filter = st.text_input("Neo4j article ID", key="dataset_db_article_filter")
    limit = st.slider("Maximum returned chunks", 1, 100, 30, key="dataset_db_limit")
    try:
        rows = search_chunks(query, limit=limit, article_id=article_filter)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Neo4j chunk search failed: {exc.__class__.__name__}. Check connection.")
        return
    if not rows:
        st.info("No matching real Chunk nodes. No synthetic chunks are shown.")
        return
    st.caption("Bounded Neo4j search; previews are real returned text prefixes, not fabricated metadata.")
    for c in rows:
        with st.expander(str(c.get("chunk_id"))):
            st.markdown(f"**Article ID:** `{c.get('article_id') or 'unavailable'}`")
            st.markdown(f"**Article title:** {c.get('article_title') or 'unavailable'}")
            st.write(c.get("preview") or "No preview returned.")


def _render_chunk(c: dict[str, Any], *, strategy: str, provenance: dict[str, Any] | None = None) -> None:
    with st.expander(f"{c.get('chunk_id', 'chunk')} · {c.get('article_id', '')}"):
        st.markdown(f"**Article ID:** `{c.get('article_id')}`  \n**Chunk ID:** `{c.get('chunk_id')}`")
        st.write(c.get("text", ""))
        safe = {k: v for k, v in c.items() if k not in {"text", "embedding"} and v not in (None, "", [])}
        st.json(safe)
        if provenance:
            st.markdown("**Internal provenance (sidecar)**")
            st.json({k: v for k, v in provenance.items() if k not in {"text", "embedding"} and v not in (None, "", [])})
        else:
            st.caption("No matching provenance sidecar entry for this chunk.")


def _filter_articles(rows: list[dict], query: str, article_id: str) -> list[dict]:
    q = query.strip().lower()
    aid = article_id.strip().lower()
    out = []
    for a in rows:
        haystack = " ".join(
            str(a.get(k, "")) for k in ("article_id", "title", "abstract", "source_dataset", "pmid", "source_id_raw")
        ).lower()
        if q and q not in haystack:
            continue
        if aid and aid not in str(a.get("article_id", "")).lower():
            continue
        out.append(a)
    return out


def _filter_chunks(rows: list[dict], query: str, article_id: str) -> list[dict]:
    q = query.strip().lower()
    aid = article_id.strip().lower()
    out = []
    for c in rows:
        haystack = " ".join(str(c.get(k, "")) for k in ("chunk_id", "article_id", "text", "strategy")).lower()
        if q and q not in haystack:
            continue
        if aid and aid not in str(c.get("article_id", "")).lower():
            continue
        out.append(c)
    return out

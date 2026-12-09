"""Knowledge Graph Explorer — real Neo4j, graph-first scientific exploration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import streamlit as st

from streamlit_app.components.graph_visualization import render_graph
from streamlit_app.components.navigation import page_header, section_header
from streamlit_app.config import chunk_output_dir
from streamlit_app.services.graph_service import (
    article_details,
    chunk_details,
    entity_details,
    evidence_chunks,
    graph_stats,
    relationships,
    sample_chunks,
    search_chunks,
    subgraph,
)

NODE_TYPES = ["Article", "Chunk", "Entity"]
RELATIONSHIP_TYPES = ["HAS_CHUNK", "MENTIONS", "SEMANTIC_SIMILAR"]
SEARCH_MODES = {
    "Scientific text": "all",
    "Search concepts": "concept",
    "Search article": "article",
    "Search chunk": "chunk",
}


def render() -> None:
    page_header(
        "Knowledge Graph Explorer",
        "Explore scientific articles, research concepts and their relationships through an interactive scientific knowledge graph.",
        eyebrow="Real Neo4j knowledge base",
    )

    st.session_state.setdefault("graph_chunk_id", "")
    st.session_state.setdefault("graph_nodes", [])
    st.session_state.setdefault("graph_edges", [])
    st.session_state.setdefault("graph_message", None)
    st.session_state.setdefault("graph_error", None)
    st.session_state.setdefault("graph_history", [])
    st.session_state.setdefault("graph_search_results", [])
    st.session_state.setdefault("graph_bootstrap_done", False)
    st.session_state.setdefault("knowledge_graph_revision", 0)
    st.session_state.setdefault("evidence_offset", 0)
    st.session_state.setdefault("evidence_query", "")
    st.session_state.setdefault("evidence_article", "")
    st.session_state.setdefault("evidence_strategy", "all")

    try:
        stats = graph_stats()
    except Exception as exc:  # noqa: BLE001
        stats = None
        st.error(
            f"Neo4j graph statistics failed: {exc.__class__.__name__}. Check connection; no placeholder graph is shown."
        )

    if stats:
        s = stats.get("stats", {})
        relationship_total = sum(
            int(s.get(key) or 0) for key in ("has_chunk", "mentions", "semantic_similar")
        )
        cols = st.columns(4)
        for col, (label, value) in zip(
            cols,
            [
                ("Articles", s.get("articles", "Unavailable")),
                ("Chunks", s.get("chunks", "Unavailable")),
                ("Entities", s.get("entities", "Unavailable")),
                ("Relationships", relationship_total if s else "Unavailable"),
            ],
        ):
            with col:
                st.metric(label, value)
        breakdown = st.columns(3)
        breakdown[0].metric("HAS_CHUNK", s.get("has_chunk", "Unavailable"))
        breakdown[1].metric("MENTIONS", s.get("mentions", "Unavailable"))
        breakdown[2].metric("SEMANTIC_SIMILAR", s.get("semantic_similar", "Unavailable"))
    else:
        st.info("Graph statistics unavailable. No counts are fabricated.")

    try:
        if not st.session_state.get("graph_samples"):
            st.session_state["graph_samples"] = sample_chunks(12)
    except Exception:  # noqa: BLE001 - sample failure shouldn't hide already rendered graph
        st.session_state["graph_samples"] = []

    sample_rows = [x for x in st.session_state.get("graph_samples", []) if x.get("chunk_id")]
    sample_options = [str(x["chunk_id"]) for x in sample_rows]
    current_chunk = st.session_state.get("graph_chunk_id")
    if current_chunk and current_chunk not in sample_options:
        sample_options.insert(0, str(current_chunk))

    # ---------- Controls directly above the main graph ----------
    st.markdown('<div class="graphrag-section-space"></div>', unsafe_allow_html=True)
    st.markdown("### Graph controls")
    st.caption("Search real scientific content, choose a real sample, narrow what is rendered, then explore.")

    controls_top = st.columns([1.15, 1.4, 1.15])
    search_mode = controls_top[0].selectbox(
        "Search by", list(SEARCH_MODES), key="graph_search_mode", help="Search concepts uses extracted scientific entities. Concept / scientific entity. Article ID + chunk_id supported."
    )
    search_query = controls_top[1].text_input(
        "Search real chunks",
        key="graph_search_query",
        placeholder="Concept, article ID, chunk ID, scientific text, p53…",
    )
    chunk_id_query = controls_top[2].text_input(
        "chunk_id", key="graph_chunk_input_value", placeholder="pubmed-…::semantic::00000"
    )

    controls_second = st.columns([1.35, 0.85, 0.85, 0.85, 0.85])
    sample_choice = controls_second[0].selectbox(
        "Graph sample selection",
        sample_options or [""],
        key="graph_sample_choice",
        format_func=_short_option,
        help="Real connected chunks from Neo4j; not synthetic samples.",
    )
    explore = controls_second[1].button("Explore", key="graph_explore", type="primary", width="stretch")
    if controls_second[2].button("Load sample", key="graph_sample", width="stretch"):
        _load_chunk("", limit=st.session_state.get("graph_limit", 50))
    controls_second[3].button("Reset", key="graph_reset", on_click=_reset_graph, width="stretch")
    fit = controls_second[4].button("Fit to screen", key="graph_fit", width="stretch")

    filters = st.columns(2)
    active_types = filters[0].multiselect("Node types", NODE_TYPES, default=NODE_TYPES, key="graph_node_types")
    active_relationships = filters[1].multiselect(
        "Relationship types",
        RELATIONSHIP_TYPES + sorted({e.get("label", "MENTIONS") for e in st.session_state["graph_edges"]} - set(RELATIONSHIP_TYPES)),
        default=RELATIONSHIP_TYPES,
        key="graph_relationship_types",
    )

    requested_chunk = chunk_id_query.strip()

    if explore:
        # Chunk ID search takes precedence; otherwise explicit chunk ID, selected sample, or currently loaded chunk.
        target = chunk_id_query.strip() or requested_chunk or str(sample_choice or "") or current_chunk or ""
        if target:
            _load_chunk(target, limit=st.session_state.get("graph_limit", 50))
        else:
            _load_chunk("", limit=st.session_state.get("graph_limit", 50))

    if fit:
        st.session_state["knowledge_graph_revision"] = int(st.session_state.get("knowledge_graph_revision", 0)) + 1
        st.rerun()

    search_col1, search_col2 = st.columns([4, 1])
    search_col1.caption(
        "Search results appear below the graph so the interactive graph remains the first scientific exploration surface."
    )
    if search_col2.button("Find chunks", key="graph_search", type="secondary", width="stretch"):
        _search(search_query, mode=SEARCH_MODES[search_mode], article_id=st.session_state.get("graph_article_filter", ""))

    with st.expander("Advanced graph settings", expanded=False):
        st.text_input("Article ID filter", key="graph_article_filter", placeholder="pubmed-…")
        limit = st.slider("Bounded relationship limit", min_value=1, max_value=100, value=50, key="graph_limit")
        rendered_query = st.text_input(
            "Filter rendered nodes", key="graph_query_filter", placeholder="Filter names, IDs, scientific text…"
        )
        adv1, adv2, adv3 = st.columns(3)
        adv1.button("Reset + sample", key="graph_reset_sample", on_click=_reset_graph, width="stretch")
        if adv2.button("Back", key="graph_back", disabled=len(st.session_state["graph_history"]) < 2, width="stretch"):
            _go_back(limit=limit)
        adv3.button("Clear filters", key="graph_clear_filters", on_click=_clear_filters, width="stretch")
        st.checkbox("Hierarchical layout", value=False, key="knowledge_graph_hierarchical")
        st.button("Reset layout", key="graph_reset_layout", on_click=_reset_layout, width="stretch")
        if st.button("Show sample", key="graph_show_sample", width="stretch"):
            _load_chunk("", limit=limit)
        st.caption(
            "Rendering only already-bounded real nodes + relationships. No whole-graph rendering; backend output caps remain in place."
        )
    rendered_query = st.session_state.get("graph_query_filter", "")

    # Auto-load one real sample once per session; never synthetic.
    if not st.session_state["graph_nodes"] and not st.session_state["graph_bootstrap_done"] and not st.session_state.get("graph_error"):
        st.session_state["graph_bootstrap_done"] = True
        _load_chunk(str(sample_choice or ""), limit=st.session_state.get("graph_limit", 50))

    nodes: list[dict[str, Any]] = st.session_state["graph_nodes"]
    edges: list[dict[str, Any]] = st.session_state["graph_edges"]
    current_chunk = st.session_state.get("graph_chunk_id")
    selected_id = st.session_state.get("graph_selected_id")

    relevant = st.session_state.get("ask_result")
    highlighted_chunks = [current_chunk] if current_chunk else []
    expanded_chunks: list[str] = []
    if relevant is not None and getattr(relevant, "retrieval", None):
        highlighted_chunks += [c.chunk_id for c in relevant.retrieval.initial_vector_results]
        expanded_chunks = [c.chunk_id for c in relevant.retrieval.graph_expanded_results]
    highlighted_entities = [n["id"] for n in nodes if n.get("type") == "Entity" and n["id"] == selected_id]
    if current_chunk:
        highlighted_entities += [
            n["id"]
            for n in nodes
            if n.get("type") == "Entity"
            and any(
                (e.get("source") == current_chunk or e.get("target") == current_chunk)
                and (e.get("source") == n["id"] or e.get("target") == n["id"])
                for e in edges
            )
        ]

    centrality_map = (
        {c.chunk_id: c.centrality for c in relevant.retrieval.final_ranked_chunks if c.centrality is not None}
        if relevant is not None and getattr(relevant, "retrieval", None)
        else {}
    )

    st.markdown("### Main interactive scientific graph")
    rendered_nodes = len(nodes)
    rendered_edges = len(edges)
    st.caption(
        f"**{rendered_nodes}** real nodes + **{rendered_edges}** real relationships loaded before view filters. "
        "Drag nodes · pan · zoom · hover · click a node · select relationships in inspector."
    )
    selected_id = render_graph(
        nodes,
        edges,
        key="knowledge_graph",
        highlighted_chunks=highlighted_chunks,
        highlighted_entities=highlighted_entities,
        expanded_chunks=expanded_chunks,
        selected_id=st.session_state.get("graph_selected_id"),
        node_types=active_types,
        relationship_types=active_relationships,
        query=rendered_query,
        height=720,
        centrality=centrality_map,
    )
    st.session_state["graph_selected_id"] = selected_id

    _render_legend()
    _render_graph_messages()
    _render_search_results()

    nodes_by_id = {str(n["id"]): n for n in nodes}
    edges_by_id = {str(e["id"]): e for e in edges}
    _render_inspector(nodes_by_id, edges_by_id, selected_id, incident_limit=50)

    # ---------- Evidence Explorer — real chunks, after the graph ----------
    _render_evidence_explorer()

    if st.session_state.get("graph_error"):
        st.error(str(st.session_state["graph_error"]))
    if st.session_state.get("graph_message") and nodes:
        st.caption(str(st.session_state["graph_message"]))


def _render_legend() -> None:
    st.markdown(
        """
<div class="graphrag-legend" aria-label="Knowledge graph legend">
  <div class="graphrag-legend-grid">
    <div><strong><span class="node-article"></span> Article</strong><span>A scientific paper.</span></div>
    <div><strong><span class="node-chunk"></span> Chunk</strong><span>A section of scientific text.</span></div>
    <div><strong><span class="node-entity"></span> Entity</strong><span>A scientific concept, gene, protein, disease or other extracted entity.</span></div>
  </div>
  <div class="graphrag-legend-grid relationships">
    <div><strong>HAS_CHUNK</strong><span>An article contains a text chunk.</span></div>
    <div><strong>MENTIONS</strong><span>A chunk refers to an extracted entity.</span></div>
    <div><strong>SEMANTIC_SIMILAR</strong><span>Two chunks have high semantic similarity.</span></div>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


def _render_graph_messages() -> None:
    if st.session_state.get("graph_message"):
        st.info(str(st.session_state["graph_message"]))


def _render_search_results() -> None:
    results = st.session_state.get("graph_search_results") or []
    if not results:
        if st.session_state.get("graph_message") == "No matching chunks in Neo4j.":
            st.info("No matching real chunks in Neo4j. Clear search + try another concept, article, chunk, or text.")
        return
    section_header("Search results", f"{len(results)} bounded real matching chunks; choose one to explore in the graph.")
    for i, item in enumerate(results):
        chunk_id = str(item.get("chunk_id") or "")
        article = item.get("article_id") or "Unavailable"
        title = item.get("article_title") or "Article title unavailable"
        preview = item.get("preview") or "No preview returned."
        with st.expander(chunk_id + (" · " + str(article) if article else ""), expanded=i == 0):
            st.markdown(f"**Article ID:** `{article}`")
            st.markdown(f"**Article title:** {title}")
            st.markdown(f"**Publication date:** {item.get('article_pub_date') or 'Unavailable'}")
            st.write(preview)
            if st.button("Explore in graph", key=f"search_result_explore_{i}"):
                _load_chunk(chunk_id, limit=int(st.session_state.get("graph_limit", 50)))


def _render_inspector(
    nodes_by_id: dict[str, dict[str, Any]], edges_by_id: dict[str, dict[str, Any]], selected_id: str | None, *, incident_limit: int
) -> None:
    section_header("Node inspector", "Click a node to inspect real properties. Missing metadata is shown as unavailable.")
    selected_key = selected_id or ""
    selected_node = nodes_by_id.get(selected_key)
    incident: list[dict[str, Any]] = []
    if selected_node:
        try:
            if selected_node.get("type") == "Chunk":
                incident = relationships(selected_key)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Relationship inspection failed: {exc.__class__.__name__}.")
            incident = []

    if not selected_node:
        if selected_key in edges_by_id:
            st.caption("A relationship id was returned; inspect actual incident relationships from a selected Chunk node.")
        st.info("No node selected. Click an Article, Chunk, or Entity in the graph.")
    else:
        n = selected_node
        n_type = str(n.get("type") or "Unknown")
        st.markdown(f"**{n_type}** · `{n['id']}`")
        if n_type == "Article":
            _render_article_inspector(str(n.get("article_id") or n["id"]), n)
        elif n_type == "Chunk":
            _render_chunk_inspector(str(n.get("chunk_id") or n["id"]), n)
        elif n_type == "Entity":
            _render_entity_inspector(n)
        else:
            safe = {k: v for k, v in n.items() if k not in {"id", "label"} and v not in (None, "", [])}
            st.json(safe)

    left, right = st.columns(2)
    with left:
        st.subheader("Source properties")
        if selected_node:
            safe = {k: v for k, v in selected_node.items() if k not in {"id", "label"} and v not in (None, "", [])}
            st.json(safe)
        else:
            st.caption("No source properties selected.")
    with right:
        st.subheader("Selected relationship")
        if selected_key in edges_by_id:
            _render_relationship(edges_by_id[selected_key])
        elif incident:
            choice = st.selectbox(
                "Inspect actual incident relationship",
                list(range(len(incident[:incident_limit]))),
                format_func=lambda i: _relationship_label(incident[:incident_limit][i]),
                key="graph_relationship_choice",
            )
            _render_relationship(incident[:incident_limit][choice])
        elif selected_node:
            st.caption("No incident relationship returned for this node.")
        else:
            st.info("Select a node; inspect real incident relationships. `streamlit-agraph` returns node selection, not edge-click events.")

    if incident:
        st.markdown("### Incident relationships")
        st.dataframe(incident, width="stretch", hide_index=True)
    elif selected_node and selected_node.get("type") == "Chunk":
        st.info("No incident relationships returned.")

    if selected_node and selected_node.get("type") == "Chunk" and st.button(
        "Expand selected chunk", key="graph_expand_selected"
    ):
        _load_chunk(selected_key, limit=int(st.session_state.get("graph_limit", 50)))


def _render_article_inspector(article_id: str, node: dict[str, Any]) -> None:
    try:
        details = article_details(article_id)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Article inspection failed: {exc.__class__.__name__}.")
        details = {}
    st.markdown(f"**Article ID:** `{article_id}`")
    st.markdown(f"**Available title:** {details.get('title') or node.get('title') or 'Unavailable'}")
    st.markdown(f"**Publication date:** {details.get('pub_date') or node.get('pub_date') or 'Unavailable'}")
    related = details.get("related_chunks") or []
    st.markdown(f"**Related chunks:** {details.get('related_chunk_count', len(related))}")
    if related:
        st.dataframe(related, width="stretch", hide_index=True)
    else:
        st.info("No related chunks returned.")


def _render_chunk_inspector(chunk_id: str, node: dict[str, Any]) -> None:
    try:
        details = chunk_details(chunk_id)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Chunk inspection failed: {exc.__class__.__name__}.")
        details = {}
    st.markdown(f"**Chunk ID:** `{chunk_id}`")
    text = str(details.get("text") or node.get("text") or "")
    st.markdown("**Text excerpt**")
    st.write(text[:1200] + ("…" if len(text) > 1200 else ""))
    if text:
        with st.expander("Full scientific text", expanded=False):
            st.write(text)
    parent = details.get("article_id") or node.get("article_id") or "Unavailable"
    st.markdown(f"**Parent article:** `{parent}`")
    if details.get("article_title"):
        st.markdown(f"**Parent article title:** {details['article_title']}")
    if details.get("article_pub_date"):
        st.markdown(f"**Publication date:** {details['article_pub_date']}")
    entities = details.get("related_entities") or []
    st.markdown("**Related entities**")
    if entities:
        st.dataframe(entities, width="stretch", hide_index=True)
    else:
        st.info("No related entities returned.")
    similar = details.get("similar_chunks") or []
    st.markdown("**Similar chunks (`SEMANTIC_SIMILAR`)**")
    if similar:
        st.dataframe(similar, width="stretch", hide_index=True)
    else:
        st.info("No similar chunks returned.")

    st.markdown("**Provenance**")
    provenance = _provenance_for_chunk(chunk_id)
    if provenance:
        safe = {
            k: v
            for k, v in provenance.items()
            if k not in {"text", "embedding"} and v not in (None, "", [], {})
        }
        st.json(safe)
    else:
        st.info("No matching generated provenance sidecar entry. Provenance is not invented.")


def _render_entity_inspector(node: dict[str, Any]) -> None:
    name = str(node.get("name") or node.get("label") or "").strip()
    entity_type = str(node.get("entity_type") or node.get("type_entity") or "").strip()
    # `_subgraph_for_chunk` uses entity_type; never confuse rendered type='Entity' with scientific type.
    if not entity_type:
        entity_type = _entity_type_from_id(str(node.get("id") or ""))
    st.markdown(f"**Name:** {name or 'Unavailable'}")
    try:
        details = entity_details(
            entity_id=str(node.get("id") or ""),
            name=name or None,
            entity_type=entity_type or None,
        )
    except Exception as exc:  # noqa: BLE001
        st.error(f"Entity inspection failed: {exc.__class__.__name__}.")
        details = {}
    actual_type = details.get("type") or entity_type or "Unavailable"
    st.markdown(f"**Type:** {actual_type}")
    st.caption("Entity type means the extracted scientific entity type, not rendered node type `Entity`.")
    related_chunks = details.get("related_chunks") or []
    related_articles = details.get("related_articles") or []
    st.markdown("**Related chunks**")
    if related_chunks:
        st.dataframe(related_chunks, width="stretch", hide_index=True)
    else:
        st.info("No related chunks returned.")
    st.markdown("**Related articles**")
    if related_articles:
        st.dataframe(related_articles, width="stretch", hide_index=True)
    else:
        st.info("No related articles returned.")


def _render_relationship(e: dict[str, Any]) -> None:
    relationship = str(e.get("label") or e.get("type") or "relationship")
    st.markdown(f"**Type:** `{relationship}`")
    st.markdown(f"**Source:** `{e.get('source', 'unavailable')}`  \n**Target:** `{e.get('target', 'unavailable')}`")
    if relationship == "HAS_CHUNK":
        st.caption("HAS_CHUNK: an article contains a text chunk.")
    elif relationship == "MENTIONS":
        st.caption("MENTIONS: a chunk refers to an extracted entity.")
    elif relationship == "SEMANTIC_SIMILAR":
        st.caption("SEMANTIC_SIMILAR: two chunks have high semantic similarity.")
    if e.get("score") is not None:
        st.metric("SEMANTIC_SIMILAR score", f"{float(e['score']):.4f}")
    if e.get("name"):
        st.markdown(f"**Entity name:** {e['name']}")
    if e.get("entity_type"):
        st.markdown(f"**Entity type:** {e['entity_type']}")
    if e.get("expansion"):
        st.caption("Expansion edge: shared-entity path discovered by real depth-2 traversal.")
    if e.get("relationship_properties"):
        with st.expander("Relationship properties", expanded=False):
            st.json(e["relationship_properties"])
    with st.expander("Relationship technical details", expanded=False):
        st.json(e)


def _reset_evidence_offset() -> None:
    st.session_state["evidence_offset"] = 0


def _clear_evidence_filters() -> None:
    st.session_state["evidence_query"] = ""
    st.session_state["evidence_article"] = ""
    st.session_state["evidence_strategy"] = "all"
    st.session_state["evidence_concept_mode"] = "Scientific text / IDs"
    st.session_state["evidence_offset"] = 0


def _render_evidence_explorer() -> None:
    section_header(
        "Evidence Explorer",
        "Search, filter, paginate and inspect real scientific chunks + provenance. This detailed list follows the graph.",
    )
    c1, c2, c3, c4 = st.columns([1.5, 1, 1, 0.7])
    evidence_query = c1.text_input(
        "Search evidence", key="evidence_query", placeholder="Chunk ID, scientific text, article, title…", on_change=_reset_evidence_offset
    )
    article_id = c2.text_input(
        "Article association / ID", key="evidence_article", placeholder="pubmed-…", on_change=_reset_evidence_offset
    )
    strategy = c3.selectbox(
        "Chunking strategy",
        ["all", "fixed_token", "sentence", "semantic"],
        key="evidence_strategy",
        on_change=_reset_evidence_offset,
    )
    page_size = c4.selectbox(
        "Page size",
        [10, 25, 50, 100],
        index=None if "evidence_limit" in st.session_state else 1,
        key="evidence_limit",
        on_change=_reset_evidence_offset,
    )

    search_type = st.selectbox(
        "Evidence search mode",
        ["Scientific text / IDs", "Concept / scientific entity"],
        key="evidence_concept_mode",
        help="Concept searches actual extracted Entity names.",
    )
    st.button("Clear evidence filters", key="evidence_clear", on_click=_clear_evidence_filters)

    offset = int(st.session_state.get("evidence_offset", 0) or 0)
    try:
        result = evidence_chunks(
            evidence_query,
            article_id=article_id,
            strategy="" if strategy == "all" else strategy,
            offset=offset,
            limit=int(page_size or 25),
            concept=search_type.startswith("Concept"),
        )
    except Exception as exc:  # noqa: BLE001
        st.error(f"Evidence search failed: {exc.__class__.__name__}. Check Neo4j; no synthetic chunks are shown.")
        return

    total = int(result.get("total") or 0)
    page_size_int = int(page_size or 25)
    if total:
        max_offset = ((total - 1) // page_size_int) * page_size_int
        if offset > max_offset:
            st.session_state["evidence_offset"] = max_offset
            st.rerun()
    else:
        offset = 0
        if st.session_state.get("evidence_offset", 0):
            st.session_state["evidence_offset"] = 0
    items = result.get("items") or []
    shown_start = offset + 1 if items else 0
    shown_end = offset + len(items)
    st.caption(f"{total} matching real chunks · showing {shown_start}–{shown_end} · article + chunk + provenance")

    nav1, nav2, _ = st.columns([1, 1, 4])
    if nav1.button("Previous", key="evidence_prev", disabled=offset <= 0):
        st.session_state["evidence_offset"] = max(0, offset - page_size_int)
        st.rerun()
    if nav2.button("Next", key="evidence_next", disabled=offset + page_size_int >= total):
        st.session_state["evidence_offset"] = offset + page_size_int
        st.rerun()

    if not items:
        st.info("No matching real Chunk nodes. Clear filters or choose another concept/article/chunk. No synthetic evidence is shown.")
        return

    for i, item in enumerate(items):
        chunk_id = str(item.get("chunk_id") or "")
        article = item.get("article_id") or "Unavailable"
        title = item.get("article_title") or "Article title unavailable"
        preview = item.get("preview") or item.get("text") or "No preview returned."
        with st.expander(f"{chunk_id} · {article}", expanded=i == 0 and offset == 0):
            st.markdown(f"**Chunk ID:** `{chunk_id}`")
            st.markdown(f"**Article ID:** `{article}`")
            st.markdown(f"**Article title:** {title}")
            st.markdown(f"**Publication date:** {item.get('article_pub_date') or 'Unavailable'}")
            st.markdown("**Chunk text preview**")
            st.write(preview)
            provenance = _provenance_for_chunk(chunk_id)
            if provenance:
                with st.expander("Provenance", expanded=False):
                    st.json(
                        {
                            k: v
                            for k, v in provenance.items()
                            if k not in {"text", "embedding"} and v not in (None, "", [], {})
                        }
                    )
            else:
                st.caption("No matching generated provenance sidecar entry; provenance remains unavailable.")
            if st.button("Explore in graph", key=f"evidence_explore_{offset}_{i}"):
                _load_chunk(chunk_id, limit=int(st.session_state.get("graph_limit", 50)))


def _search(query: str, *, mode: str, article_id: str = "") -> None:
    st.session_state["graph_error"] = None
    st.session_state["graph_message"] = None
    try:
        st.session_state["graph_search_results"] = search_chunks(
            query,
            limit=20,
            article_id=article_id.strip() or None,
            search_type=mode,
        )
        st.session_state["graph_message"] = None if st.session_state["graph_search_results"] else "No matching chunks in Neo4j."
    except Exception as exc:  # noqa: BLE001
        st.session_state["graph_search_results"] = []
        st.session_state["graph_error"] = f"Chunk search failed: {exc.__class__.__name__}."
    st.rerun()


def _reset_layout() -> None:
    st.session_state["knowledge_graph_revision"] = int(st.session_state.get("knowledge_graph_revision", 0)) + 1
    st.session_state["knowledge_graph_hierarchical"] = False


def _reset_graph() -> None:
    """Reset as a Streamlit on_click callback; render will load one real sample."""
    st.session_state["graph_nodes"] = []
    st.session_state["graph_edges"] = []
    st.session_state["graph_search_results"] = []
    st.session_state["graph_search_query"] = ""
    st.session_state["graph_chunk_input_value"] = ""
    st.session_state["graph_chunk_id"] = ""
    st.session_state["graph_query_filter"] = ""
    st.session_state["graph_article_filter"] = ""
    st.session_state["graph_node_types"] = NODE_TYPES
    st.session_state["graph_relationship_types"] = RELATIONSHIP_TYPES
    st.session_state["graph_selected_id"] = None
    st.session_state["graph_history"] = []
    st.session_state["graph_bootstrap_done"] = False
    st.session_state["knowledge_graph_revision"] = int(st.session_state.get("knowledge_graph_revision", 0)) + 1
    st.session_state["knowledge_graph_hierarchical"] = False
    st.session_state["evidence_query"] = ""
    st.session_state["evidence_article"] = ""
    st.session_state["evidence_strategy"] = "all"
    st.session_state["evidence_concept_mode"] = "Scientific text / IDs"
    st.session_state["evidence_limit"] = 25
    st.session_state["evidence_offset"] = 0


def _clear_filters() -> None:
    st.session_state["graph_query_filter"] = ""
    st.session_state["graph_node_types"] = NODE_TYPES
    st.session_state["graph_relationship_types"] = RELATIONSHIP_TYPES
    st.session_state["graph_search_query"] = ""
    st.session_state["graph_article_filter"] = "" 


def _go_back(*, limit: int) -> None:
    history = st.session_state["graph_history"]
    current = st.session_state.get("graph_chunk_id", "")
    target = next((x for x in reversed(history[:-1]) if x != current), history[-2] if len(history) >= 2 else "")
    if history:
        history.pop()
    _load_chunk(target or "", limit=limit, record_history=False)


def _relationship_label(item: dict[str, Any]) -> str:
    direction = "→" if item.get("outgoing") else "←"
    other = item.get("other_id") or item.get("other_label") or ""
    return f"{item.get('label', 'relationship')} {direction} {other}".strip()


def _load_chunk(chunk_id: str, *, limit: int = 50, record_history: bool = True) -> None:
    st.session_state["graph_error"] = None
    st.session_state["graph_message"] = None
    try:
        result = subgraph(chunk_id.strip() or None, limit=limit)
    except Exception as exc:  # noqa: BLE001
        st.session_state["graph_error"] = f"Graph request failed: {exc.__class__.__name__}. Check Neo4j."
        st.session_state["graph_nodes"] = []
        st.session_state["graph_edges"] = []
        return
    st.session_state["graph_nodes"] = result.get("nodes", [])
    st.session_state["graph_edges"] = result.get("edges", [])
    st.session_state["graph_message"] = result.get("message")
    resolved = result.get("chunk_id")
    if resolved:
        previous = st.session_state.get("graph_chunk_id", "")
        st.session_state["graph_chunk_id"] = str(resolved)
        st.session_state["graph_bootstrap_done"] = True
        if record_history:
            history = st.session_state.setdefault("graph_history", [])
            if previous != resolved or not history:
                history.append(str(resolved))
            st.session_state["graph_history"] = history[-20:]
    elif result.get("message"):
        st.session_state["graph_message"] = result["message"]
    st.rerun()


def _short_option(value: str) -> str:
    if not value:
        return "Choose a real scientific chunk…"
    if len(value) <= 58:
        return value
    parts = value.split("::")
    return "…" + (parts[-1] if len(parts) > 1 else value[-45:])


def _entity_type_from_id(entity_id: str) -> str:
    if not entity_id.startswith("entity::"):
        return ""
    rest = entity_id[len("entity::") :]
    return rest.rsplit("::", 1)[1] if "::" in rest else ""


@st.cache_data(ttl=60, show_spinner=False)
def _provenance_for_chunk(chunk_id: str) -> dict[str, Any] | None:
    """Find real generated sidecar provenance; short cache, never invent fields. Uses no DB writes."""
    if not chunk_id:
        return None
    parts = chunk_id.split("::")
    strategy = parts[1] if len(parts) >= 3 else ""
    if strategy not in {"fixed_token", "sentence", "semantic"}:
        return None
    path = chunk_output_dir() / f"{strategy}.provenance.jsonl"
    if not isinstance(path, Path):
        path = Path(str(path))
    if not path.exists():
        return None
    try:
        with path.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                value = json.loads(line)
                if isinstance(value, dict) and value.get("chunk_id") == chunk_id:
                    return value
    except (OSError, json.JSONDecodeError):
        return None
    return None


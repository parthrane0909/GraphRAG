"""Interactive real graph rendering via streamlit-agraph (Vis-Network), bounded."""

from __future__ import annotations

from typing import Any

import streamlit as st
from streamlit_agraph import Config, Edge, Node, agraph


def render_graph(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    *,
    key: str,
    highlighted_chunks: list[str] | None = None,
    highlighted_entities: list[str] | None = None,
    expanded_chunks: list[str] | None = None,
    selected_id: str | None = None,
    node_types: list[str] | None = None,
    relationship_types: list[str] | None = None,
    query: str = "",
    height: int = 560,
    centrality: dict[str, float] | None = None,
    max_nodes: int = 300,
    max_edges: int = 600,
) -> str | None:
    """Render real node/edge data. Search/filter applies to already bounded DB output; output caps for UI safety."""
    highlighted_chunks = highlighted_chunks or []
    highlighted_entities = highlighted_entities or []
    expanded_chunks = expanded_chunks or []
    centrality = centrality or {}

    query_lower = query.strip().lower()
    active_types = set(node_types) if node_types is not None else {"Article", "Chunk", "Entity"}
    active_relationships = set(relationship_types) if relationship_types is not None else None

    matching_ids = {str(n["id"]) for n in nodes if _node_matches(n, query_lower)}
    if query_lower:
        keep = set(matching_ids)
        for e in edges:
            if str(e["source"]) in matching_ids or str(e["target"]) in matching_ids:
                keep.add(str(e["source"]))
                keep.add(str(e["target"]))
    else:
        keep = {str(n["id"]) for n in nodes}

    filtered_nodes = [n for n in nodes if str(n["id"]) in keep and str(n.get("type", "Chunk")) in active_types][
        :max_nodes
    ]
    node_ids = {str(n["id"]) for n in filtered_nodes}
    filtered_edges = [
        e
        for e in edges
        if str(e["source"]) in node_ids
        and str(e["target"]) in node_ids
        and (active_relationships is None or str(e.get("label", "MENTIONS")) in active_relationships)
    ][:max_edges]

    if not filtered_nodes:
        st.info("No real graph nodes match the current filters. Clear filters or choose another real chunk.")
        return None

    agraph_nodes: list[Node] = []
    for n in filtered_nodes:
        node_id = str(n["id"])
        node_type = str(n.get("type", "Chunk"))
        label = str(n.get("label") or node_id)
        highlighted = node_id in highlighted_chunks or node_id in highlighted_entities or node_id == selected_id
        expanded = node_id in expanded_chunks
        c = centrality.get(node_id)
        color: str | dict[str, str] = _node_color(node_type)
        if highlighted:
            color = {"background": "#070707", "border": "#070707"}
        elif expanded:
            color = {"background": "#5D5D5D", "border": "#070707"}
        title_lines = [f"{node_type}: {node_id}", str(n.get("name") or n.get("article_id") or n.get("chunk_id") or "")]
        if n.get("entity_type"):
            title_lines.append("Entity type: " + str(n["entity_type"]))
        if n.get("article_title"):
            title_lines.append("Article: " + str(n["article_title"]))
        if n.get("text"):
            title_lines.append(str(n["text"])[:500])
        if c is not None:
            title_lines.append(f"Normalized centrality: {c:.4f}")
        shape = {"Article": "square", "Chunk": "dot", "Entity": "diamond"}.get(node_type, "dot")
        agraph_nodes.append(
            Node(
                id=node_id,
                label=label,
                title="\n".join(x for x in title_lines if x),
                color=color,
                shape=shape,
                size=24 if highlighted else 20 if expanded else 14 if node_type == "Entity" else 18,
                **({"borderWidth": 3} if highlighted else {}),
            )
        )

    agraph_edges: list[Edge] = []
    for e in filtered_edges:
        relationship = str(e.get("label", "MENTIONS"))
        style = _edge_color(relationship)
        title = relationship
        if e.get("score") is not None:
            title += f"\nscore={e['score']}"
        if e.get("name"):
            title += f"\n{name_or_type(e)}"
        if e.get("expansion"):
            title += "\nexpansion"
        agraph_edges.append(
            Edge(
                source=str(e["source"]),
                target=str(e["target"]),
                id=str(e.get("id") or f"{e['source']}->{e['target']}:{relationship}"),
                label=relationship,
                title=title,
                color=style,
                dashes=relationship == "SEMANTIC_SIMILAR" or bool(e.get("expansion")),
                arrows="to",
                width=2 if relationship == "SEMANTIC_SIMILAR" else 1,
            )
        )

    revision = int(st.session_state.get(f"{key}_revision", 0))
    config = Config(
        width="100%",
        height=height,
        directed=True,
        physics=not st.session_state.get(f"{key}_hierarchical", False),
        hierarchical=bool(st.session_state.get(f"{key}_hierarchical", False)),
    )
    config_data = config.to_dict()
    config_data.pop("groups", None)  # component rejects null groups; no synthetic groups
    config_data["width"] = "100%"
    config_data["height"] = f"{height}px"
    config_data.update(
        {
            "interaction": {
                "navigationButtons": True,
                "zoomView": True,
                "dragView": True,
                "dragNodes": True,
                "keyboard": {"enabled": True},
                "hover": True,
                "tooltipDelay": 120,
            },
            "nodes": {"shape": "dot", "font": {"size": 12}},
            "edges": {"smooth": {"enabled": True, "type": "dynamic"}},
        }
    )
    layout = config_data.setdefault("layout", {})
    if isinstance(layout, dict):
        hierarchical_layout = layout.setdefault("hierarchical", {})
        if isinstance(hierarchical_layout, dict):
            hierarchical_layout["direction"] = "LR"

    physics = config_data.setdefault("physics", {})
    if isinstance(physics, dict):
        physics["enabled"] = not st.session_state.get(f"{key}_hierarchical", False)
        stabilization = physics.setdefault("stabilization", {})
        if isinstance(stabilization, dict):
            stabilization["fit"] = True
    # Fit/reset/layout actions re-render; native component physics + fit performs fit-to-screen.
    _ = revision
    config.__dict__ = config_data
    return agraph(nodes=agraph_nodes, edges=agraph_edges, config=config)


def name_or_type(e: dict[str, Any]) -> str:
    return str(e.get("name") or e.get("entity_type") or "")


def _node_matches(n: dict[str, Any], query: str) -> bool:
    if not query:
        return True
    haystack = " ".join(
        str(n.get(k, ""))
        for k in ("id", "label", "name", "article_id", "chunk_id", "article_title", "text", "entity_type")
    ).lower()
    return query in haystack


def _node_color(node_type: str) -> str:
    return {"Article": "#070707", "Chunk": "#5D5D5D", "Entity": "#A6A6A6"}.get(node_type, "#5D5D5D")


def _edge_color(relationship: str) -> str:
    return {"MENTIONS": "#5D5D5D", "HAS_CHUNK": "#070707", "SEMANTIC_SIMILAR": "#070707"}.get(relationship, "#E5E5E5")

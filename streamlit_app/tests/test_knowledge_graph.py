from __future__ import annotations

from streamlit.testing.v1 import AppTest

from streamlit_app.pages import knowledge_graph


def kg_app() -> AppTest:
    at = AppTest.from_function(_kg_page)
    at.run(timeout=30)
    return at


def _kg_page() -> None:
    from streamlit_app.pages.knowledge_graph import render

    render()


def test_graph_rendering_and_controls() -> None:
    at = kg_app()
    assert not at.exception
    for label in (
        "Search real chunks",
        "chunk_id",
        "Explore",
        "Show sample",
        "Reset + sample",
        "Node types",
        "Relationship types",
        "Filter rendered nodes",
    ):
        assert label in [x.label for x in [*at.text_input, *at.button, *at.multiselect]] or any(
            label in str(x.value) for x in at.markdown
        )


def test_graph_load_real_results_filters_and_selection(monkeypatch) -> None:
    nodes = [
        {"id": "A1", "label": "A1", "type": "Article", "article_id": "A1"},
        {"id": "c1", "label": "c1", "type": "Chunk", "chunk_id": "c1", "article_id": "A1", "text": "p53"},
        {"id": "entity::p53::GENE_OR_GENE_PRODUCT", "label": "p53", "type": "Entity", "name": "p53"},
    ]
    edges = [
        {"id": "a", "source": "A1", "target": "c1", "label": "HAS_CHUNK"},
        {"id": "m", "source": "c1", "target": "entity::p53::GENE_OR_GENE_PRODUCT", "label": "MENTIONS", "name": "p53"},
    ]
    monkeypatch.setattr(
        knowledge_graph,
        "graph_stats",
        lambda: {
            "stats": {k: 1 for k in ("articles", "chunks", "entities", "has_chunk", "mentions", "semantic_similar")}
        },
    )
    monkeypatch.setattr(
        knowledge_graph,
        "subgraph",
        lambda chunk_id=None, *, limit=50: {"chunk_id": "c1", "nodes": nodes, "edges": edges, "message": None},
    )
    monkeypatch.setattr(
        knowledge_graph,
        "relationships",
        lambda chunk_id: [
            {
                "label": "MENTIONS",
                "other_id": "entity::p53::GENE_OR_GENE_PRODUCT",
                "other_label": "p53",
                "outgoing": True,
                "relationship_properties": {},
            }
        ],
    )
    at = kg_app()
    next(b for b in at.button if b.label == "Show sample").click().run(timeout=30)
    assert not at.exception
    assert at.session_state["graph_nodes"] == nodes
    assert at.session_state["graph_edges"] == edges
    # Filtering does not mutate actual loaded graph.
    at.multiselect(key="graph_node_types").set_value(["Chunk", "Entity"]).run(timeout=30)
    assert at.session_state["graph_nodes"] == nodes
    at.session_state["graph_selected_id"] = "c1"
    at.run(timeout=30)
    assert not at.exception


def test_empty_and_error_states(monkeypatch) -> None:
    monkeypatch.setattr(knowledge_graph, "graph_stats", dict)
    monkeypatch.setattr(
        knowledge_graph,
        "subgraph",
        lambda *a, **k: {
            "chunk_id": None,
            "nodes": [],
            "edges": [],
            "message": "No Chunk nodes are available in Neo4j.",
        },
    )
    at = kg_app()
    next(b for b in at.button if b.label == "Show sample").click().run(timeout=30)
    assert not at.exception


def test_graph_mapping_preserves_actual_ids_and_relationships() -> None:
    from streamlit_app.services.graph_service import graph_from_retrieval

    c = type("C", (), {"chunk_id": "c1", "article_id": "A1", "score": 0.86})()
    nodes, edges = graph_from_retrieval([c])
    assert {n["id"] for n in nodes} == {"c1", "A1"}
    assert edges[0]["label"] == "HAS_CHUNK" and edges[0]["source"] == "A1" and edges[0]["target"] == "c1"


def test_graph_first_controls_legend_inspector_and_evidence_explorer_layout() -> None:
    source = __import__("pathlib").Path(knowledge_graph.__file__).read_text()
    header = source.index('page_header(\n        "Knowledge Graph Explorer"')
    controls = source.index("Graph controls", header)
    main = source.index("Main interactive scientific knowledge graph" if False else "Main interactive scientific graph", controls)
    evidence = source.index("_render_evidence_explorer()", main)
    assert header < controls < main < evidence
    assert "Evidence Explorer" in source
    assert "No chunk list" not in source  # documentation wording doesn't affect runtime; actual list checked structurally
    # No chunk list is rendered by any helper before main graph.
    assert "_render_evidence_explorer()" not in source[header:main]
    for label in (
        "Search",
        "Concept / scientific entity",
        "Article ID",
        "Chunk ID",
        "Graph sample selection",
        "Explore",
        "Reset",
        "Fit to screen",
        "Node types",
        "Relationship types",
        "Advanced graph settings",
        "HAS_CHUNK",
        "MENTIONS",
        "SEMANTIC_SIMILAR",
    ):
        assert label in source
    for detail in (
        "Article ID",
        "Available title",
        "Publication date",
        "Related chunks",
        "Chunk ID",
        "Text excerpt",
        "Parent article",
        "Related entities",
        "Similar chunks",
        "Name",
        "Type",
        "Related articles",
        "Provenance",
    ):
        assert detail in source


def test_evidence_explorer_filters_pagination_and_provenance_contract() -> None:
    source = __import__("pathlib").Path(knowledge_graph.__file__).read_text()
    for contract in (
        "evidence_query",
        "evidence_article",
        "evidence_strategy",
        "evidence_limit",
        "evidence_offset",
        "Previous",
        "Next",
        "fixed_token",
        "sentence",
        "semantic",
        "article_id",
        "preview",
        "_provenance_for_chunk",
    ):
        assert contract in source

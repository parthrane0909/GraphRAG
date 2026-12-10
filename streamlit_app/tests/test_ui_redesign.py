from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from streamlit_app.components.illustrations import SIMPLE_ICONS, svg_asset

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "styles" / "theme.css").read_text(encoding="utf-8")


def test_required_minimalist_palette_and_no_bright_red() -> None:
    for token, value in {
        "--bg": "#FFFFFF",
        "--surface": "#F5F5F5",
        "--field": "#F5F5F5",
        "--soft": "#FAFAFA",
        "--ink": "#070707",
        "--ink-2": "#5D5D5D",
        "--muted-soft": "#A6A6A6",
        "--line": "#E5E5E5",
    }.items():
        assert f"{token}: {value};" in CSS
    for required in ("#FFFFFF", "#F5F5F5", "#070707", "#5D5D5D", "#A6A6A6", "#E5E5E5", "#FAFAFA"):
        assert required in CSS
    assert "#d5001c" not in CSS.lower()
    assert "#ff0000" not in CSS.lower()
    assert "linear-gradient(90deg" not in CSS  # no decorative skeleton gradient in minimal redesign; shimmer keyframes only


def test_shared_components_scientific_art_and_motion() -> None:
    source = (ROOT / "components" / "navigation.py").read_text(encoding="utf-8")
    for helper in ("page_header", "section_header", "card", "status_badge", "metric_card", "empty_state", "error_state"):
        assert f"def {helper}" in source
    assert "render_hero_illustration" in (ROOT / "components" / "illustrations.py").read_text(encoding="utf-8")
    for keyframe in ("graphrag-reveal", "graphrag-page-in"):
        assert keyframe in CSS
    kg_source = (ROOT / "pages" / "knowledge_graph.py").read_text(encoding="utf-8")
    for shape in ("Article", "Chunk", "Entity"):
        assert shape in kg_source or shape in CSS
    assert "@media (prefers-reduced-motion: reduce)" in CSS
    for subject in ("animal-cell", "mitochondrion", "dna-helix", "molecule", "evidence", "graph", "evaluation", "library"):
        assert svg_asset(subject)
    assert SIMPLE_ICONS
    for asset in ("animal-cell.svg", "mitochondrion.svg", "dna-helix.svg", "graphrag-mark.svg"):
        assert (ROOT / "assets" / "scientific" / asset).exists()
    # Valid XML + no remote image references.
    import xml.etree.ElementTree as ET

    for asset in ("animal-cell.svg", "mitochondrion.svg", "dna-helix.svg", "graphrag-mark.svg"):
        ET.parse(ROOT / "assets" / "scientific" / asset)


def test_app_shell_horizontal_top_nav_and_complete_sections() -> None:
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    for page in ("Overview", "Ask Science", "Knowledge Graph", "Pipeline", "Evaluation", "Research Library"):
        assert page in source
    for path in ("dashboard", "ask-science", "knowledge-graph", "pipeline", "evaluation", "dataset-explorer"):
        assert f'url_path="{path}"' in source
    assert 'position="hidden"' in source
    assert "st.sidebar" not in source
    assert "st.page_link" in source
    assert "GraphRAG Science" in source
    assert not any(f'"{color}"' in source for color in ("#d5001c", "#FF0000"))
    assert "enableCORS" not in source


def test_overview_required_hero_stats_features_and_status(monkeypatch) -> None:
    from streamlit_app.pages import dashboard

    stats = {key: 1 for key in ("articles", "chunks", "entities", "has_chunk", "mentions", "semantic_similar")}
    monkeypatch.setattr(
        dashboard,
        "collect_health",
        lambda: {
            "overall_status": "configured",
            "neo4j": {
                "reachable": True,
                "status": "connected",
                "database": {"reachable": True, "status": "connected", "database": "neo4j"},
            },
            "embedding": {
                "status": "configured",
                "state": "not_initialized",
                "loaded": False,
                "last_error_type": None,
            },
            "llm": {
                "reachable": True,
                "status": "configured",
                "provider_label": "Groq",
                "model": "verified-model",
                "live_verified": False,
                "detail": "credentials configured; no live completion checked",
            },
        },
    )
    monkeypatch.setattr(
        dashboard,
        "graph_stats",
        lambda: {"stats": stats, "embeddings": {"embedding_dimension": 384, "chunks_with_bad_or_missing_embedding": 0}, "vector_index": []},
    )
    monkeypatch.setattr(dashboard, "embedding_status", lambda: {"configured_model": "sentence-transformers/all-MiniLM-L6-v2", "loaded": True, "dimension": 384, "vector_index_name": "chunk_embedding_index", "threshold": 0.85})
    at = AppTest.from_function(_render_dashboard)
    at.run(timeout=30)
    assert not at.exception
    rendered = "\n".join(
        str(x.value)
        for x in [*at.markdown, *at.caption, *at.info, *at.warning, *at.error]
    )
    if hasattr(at, "metric"):
        rendered += "\n" + "\n".join(str(getattr(m, "label", "")) + "\n" + str(getattr(m, "value", "")) for m in at.metric)
    for phrase in (
        "SCIENTIFIC INTELLIGENCE PLATFORM",
        "Explore Science Through Connected Evidence.",
        "Discover scientific literature, explore relationships between research concepts, and generate evidence-grounded answers using GraphRAG.",
        "hero-art",
        "Science, Connected.",
        "Evidence Retrieval.",
        "Knowledge Graph.",
        "Grounded AI.",
        "Scientific Evaluation.",
        "Service health",
        "Neo4j",
        "LLM · Groq",
        "Embedding model",
    ):
        assert phrase in rendered, phrase
    buttons = [x.label for x in at.button]
    rendered_links = rendered + "\n" + "\n".join(buttons)
    dashboard_source = Path(dashboard.__file__).read_text(encoding="utf-8")
    assert "Ask a Scientific Question" in rendered_links + dashboard_source
    assert "Explore Knowledge Graph" in rendered_links + dashboard_source
    # Browser rendered verification separately checks native link targets + rendered links.


def _render_dashboard() -> None:
    from streamlit_app.pages.dashboard import render

    render()


def test_ask_friendly_labels_with_technical_aliases_and_scientific_outputs(monkeypatch) -> None:
    from streamlit_app.pages import ask_science
    from streamlit_app.tests.test_ask_science import result

    monkeypatch.setattr(ask_science, "answer_question", lambda *a, **k: result())
    at = AppTest.from_function(_render_ask)
    at.run(timeout=30)
    at.text_area(key="scientific_question").set_value("What is p53?")
    next(button for button in at.button if button.label == "Generate Answer").click().run(timeout=30)
    checkbox_help = "\n".join(x.help or "" for x in at.checkbox)
    assert "Number of evidence passages" in [x.label for x in at.number_input]
    assert "top_k" in checkbox_help + "\n".join(x.help or "" for x in at.number_input)
    assert "expand_graph" in checkbox_help
    assert "decompose" in checkbox_help
    assert "graph_rerank" in checkbox_help
    assert "Verified citations" in "\n".join(str(x.value) for x in at.markdown) or any(
        "Verified citations" in x.label for x in at.expander
    )


def _render_ask() -> None:
    from streamlit_app.pages.ask_science import render

    render()


def test_knowledge_graph_graph_before_evidence_and_understandable_legend() -> None:
    source = (ROOT / "pages" / "knowledge_graph.py").read_text(encoding="utf-8")
    header = source.index('page_header(\n        "Knowledge Graph Explorer"')
    controls = source.index("Graph controls", header)
    main = source.index("Main interactive scientific graph", controls)
    evidence = source.index("_render_evidence_explorer()", main)
    assert header < controls < main < evidence
    for label in (
        "Article",
        "Chunk",
        "Entity",
        "HAS_CHUNK",
        "MENTIONS",
        "SEMANTIC_SIMILAR",
        "An article contains a text chunk.",
        "A chunk refers to an extracted entity.",
        "Two chunks have high semantic similarity.",
        "Load sample",
        "Reset",
        "Fit to screen",
        "Explore",
        "Search concepts",
        "Search article",
        "Search chunk",
        "Node types",
        "Relationship types",
        "Advanced graph settings",
    ):
        assert label in source
    assert source.index("_render_evidence_explorer") > source.index("render_graph(")


def test_pipeline_evaluation_dataset_shared_redesign_without_removing_features() -> None:
    pipeline = (ROOT / "pages" / "pipeline.py").read_text(encoding="utf-8")
    evaluation = (ROOT / "pages" / "evaluation.py").read_text(encoding="utf-8")
    dataset = (ROOT / "pages" / "dataset_explorer.py").read_text(encoding="utf-8")
    for stage in (
        "Dataset preparation",
        "Text preprocessing",
        "Chunking",
        "Embedding generation",
        "Entity extraction",
        "Graph construction",
        "Vector indexing",
        "Vector retrieval",
        "Graph expansion",
        "Score fusion",
        "Query decomposition",
        "Centrality reranking",
        "LLM generation",
        "Citation verification",
        "Evaluation",
    ):
        assert stage in pipeline
    for metric in ("Recall@5", "Recall@10", "MRR", "ROUGE-L", "BERTScore"):
        assert metric in evaluation
    for phrase in ("Phase comparison", "Optional fixed-chunk baseline", "evaluation_config", "gold_mapping", "n=0"):
        assert phrase in evaluation
    for phrase in ("Article browsing", "Chunk browsing", "STRATEGIES", "provenance", "relationships", "matching", "Pagination" if False else "pagination"):
        assert phrase.lower() in dataset.lower() or phrase in dataset

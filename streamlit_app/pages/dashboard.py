"""Dashboard — actual backend/database + generated-artifact status. No startup ingestion."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.core.config import get_settings
from streamlit_app.components.illustrations import render_hero_illustration, svg_asset
from streamlit_app.components.navigation import section_header
from streamlit_app.config import chunk_output_dir, evaluation_output_dir, processed_dir, read_json
from streamlit_app.services.graph_service import graph_stats
from streamlit_app.services.graphrag_service import embedding_status
from streamlit_app.services.health_service import collect_health


def render() -> None:
    hero_cols = st.columns([1.05, 0.95], gap="large", vertical_alignment="center")
    with hero_cols[0]:
        st.markdown('<p class="hero-eyebrow">SCIENTIFIC INTELLIGENCE PLATFORM</p>', unsafe_allow_html=True)
        st.markdown(
            '<h1 class="hero-title">Explore Science Through Connected Evidence.</h1>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<p class="hero-description">Discover scientific literature, explore relationships between research concepts, '
            'and generate evidence-grounded answers using GraphRAG.</p>',
            unsafe_allow_html=True,
        )
        action_cols = st.columns(2, gap="small")
        action_cols[0].link_button(
            "Ask a Scientific Question", "/ask-science", type="primary", width="stretch", icon=":material/search:"
        )
        action_cols[1].link_button(
            "Explore Knowledge Graph", "/knowledge-graph", width="stretch", icon=":material/hub:"
        )
    with hero_cols[1]:
        render_hero_illustration()

    refresh = st.button("Refresh real backend status", key="dashboard_refresh")
    if refresh:
        _clear_dashboard_caches()

    # Cached resource is not used for stats; each refresh performs fresh reads.
    try:
        health = collect_health()
    except Exception as exc:  # noqa: BLE001
        st.error(f"Could not check backend services: {exc.__class__.__name__}. No statistics are invented.")
        health = {}

    section_header("Service health", "Real backend, graph, model, provider and optional API readiness; unavailable is shown honestly.")
    api = health.get("backend_api", {})
    neo4j = health.get("neo4j", {})
    emb_health = health.get("embedding", {})
    llm = health.get("llm", {})
    neo4j_database = neo4j.get("database", {}) if isinstance(neo4j.get("database"), dict) else {}
    llm_label = f"LLM · {llm.get('provider_label', 'LLM')}"
    services = [
        ("Backend / Streamlit", "Connected"),
        ("FastAPI (optional)", api.get("status", "not_required")),
        ("Neo4j connection", neo4j.get("status", "offline")),
        ("Neo4j database", neo4j_database.get("status", "not_checked")),
        ("Embedding model", emb_health.get("status", "configured")),
        (llm_label, llm.get("status", "offline")),
    ]
    cols = st.columns(len(services))
    for col, (label, value) in zip(cols, services):
        with col:
            st.metric(label, str(value).replace("_", " ").title())
    st.caption(
        f"Overall: **{health.get('overall_status', 'unavailable')}**. FastAPI is optional. "
        "LLM status is configuration/inventory unless a live completion is explicitly run; embedding 'Configured' is lazy, not a failure."
    )
    if llm.get("detail"):
        st.caption(str(llm["detail"]))
    if emb_health.get("state"):
        st.caption(
            f"Embedding state: **{emb_health.get('state')}** · loaded: {emb_health.get('loaded')} · "
            f"last safe error type: {emb_health.get('last_error_type') or 'none'}"
        )
    if not neo4j.get("reachable"):
        category = neo4j.get("error_category") or "unknown"
        error_type = neo4j.get("error_type") or "unknown"
        st.warning(
            f"Neo4j is unavailable ({category}: {error_type}). Graph counts cannot be loaded; no replacement data is shown. "
            "Local Docker users can start an existing `graphrag-neo4j`; Community Cloud requires a remotely accessible Neo4j."
        )
        with st.expander("Neo4j local + Community Cloud connection checklist", expanded=False):
            from streamlit_app.cloud_config import neo4j_connection_guidance

            for hint in neo4j_connection_guidance():
                st.caption(hint)
    elif neo4j_database.get("reachable") is False:
        st.warning(
            "Neo4j driver connectivity succeeded, but the configured database failed a read-only query "
            f"({neo4j_database.get('error_category') or 'unknown'}: {neo4j_database.get('error_type') or 'unknown'}). "
            "Check NEO4J_DATABASE and user access; no graph data was changed."
        )
    if not llm.get("reachable"):
        st.warning(
            "Configured LLM is unavailable. Check provider + model + secrets; question answering cannot complete without it. "
            "Community Cloud cannot reach localhost Ollama. No model or provider was silently switched."
        )
        with st.expander("Ollama local + hosted remote LLM checklist", expanded=False):
            from streamlit_app.cloud_config import llm_connection_guidance

            for hint in llm_connection_guidance():
                st.caption(hint)

    section_header("Knowledge base", "Current Neo4j counts and embedding + vector-index health. No hardcoded totals.")
    try:
        graph = graph_stats()
    except Exception as exc:  # noqa: BLE001
        st.error(f"Graph statistics failed: {exc.__class__.__name__}. Check Neo4j; no synthetic counts are shown.")
        graph = None

    if graph:
        stats = graph.get("stats", {})
        relationship_total = sum(int(stats.get(k) or 0) for k in ("has_chunk", "mentions", "semantic_similar"))
        tiles = [
            ("Articles", stats.get("articles")),
            ("Chunks", stats.get("chunks")),
            ("Entities", stats.get("entities")),
            ("Relationships", relationship_total if stats else None),
        ]
        cols = st.columns(4)
        for col, (label, value) in zip(cols, tiles):
            with col:
                st.metric(label, value if value is not None else "Unavailable")
        breakdown = st.columns(3)
        breakdown[0].metric("HAS_CHUNK", stats.get("has_chunk", "Unavailable"))
        breakdown[1].metric("MENTIONS", stats.get("mentions", "Unavailable"))
        breakdown[2].metric("SEMANTIC_SIMILAR", stats.get("semantic_similar", "Unavailable"))

        st.markdown('<div class="section-header"><p class="section-eyebrow">SCIENCE, CONNECTED</p><h2>Science, Connected.</h2></div>', unsafe_allow_html=True)
        feature_items = [
            ("evidence", "Evidence Retrieval.", "Find relevant scientific passages with vector search, graph expansion, fusion and reranking."),
            ("graph", "Knowledge Graph.", "Explore articles, research concepts and evidence relationships across scientific literature."),
            ("ai", "Grounded AI.", "Generate readable answers supported by retrieved evidence and verified scientific citations."),
            ("evaluation", "Scientific Evaluation.", "Inspect retrieval quality, answer metrics, matching limitations and reproducible results."),
        ]
        feature_html = '<div class="feature-grid four">' + "".join(
            f'<article class="feature-card"><div class="feature-icon">{svg_asset(icon)}</div>'
            f'<h3>{title}</h3><p>{description}</p></article>'
            for icon, title, description in feature_items
        ) + '</div>'
        st.markdown(feature_html, unsafe_allow_html=True)
        embeddings = graph.get("embeddings", {})
        vector_index = graph.get("vector_index", [])
        st.caption(
            f"Embedding dimension: {embeddings.get('embedding_dimension', 'unavailable')} · "
            f"Chunks with bad/missing embedding: {embeddings.get('chunks_with_bad_or_missing_embedding', 'unavailable')} · "
            f"Embeddings checked: {embeddings.get('chunks', 'unavailable')}"
        )
        if vector_index:
            st.dataframe(vector_index, width="stretch", hide_index=True)
        else:
            st.info("No vector index details returned. No index presence is claimed.")
    else:
        st.info("Graph statistics unavailable. No counts are fabricated.")

    section_header("Retrieval + pipeline configuration", "Actual settings used by retrieval, graph expansion, fusion, centrality, embeddings and generation.")
    settings = get_settings()
    emb = embedding_status()
    config = {
        "embedding_model": emb["configured_model"],
        "embedding_model_loaded": emb["loaded"],
        "embedding_dimension": emb["dimension"],
        "embedding_batch_size": settings.embedding_batch_size,
        "vector_index_name": emb["vector_index_name"],
        "similarity_function": "cosine",
        "semantic_similarity_threshold": emb["threshold"],
        "retrieval_top_k": settings.retrieval_top_k,
        "graph_expansion_depth": settings.graph_expansion_depth,
        "expand_graph_default": settings.graph_expand,
        "fusion_alpha": settings.fusion_alpha,
        "fusion_beta": settings.fusion_beta,
        "score_formula": "S = alpha * V + beta * G; G = 1 / (1 + d)",
        "query_decomposition_default": False,
        "centrality_rerank_default": False,
        "centrality_algorithm": settings.centrality_algorithm,
        "centrality_lambda": settings.centrality_lambda,
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
        "chunking_strategy": settings.chunking_strategy,
    }
    with st.expander("Raw retrieval + pipeline configuration", expanded=False):
        st.json(config)

    section_header("Dataset + generated artifacts", "Reproducible source, matching evaluation, chunks, provenance, visualizations and evaluation outputs.")
    processed = processed_dir()
    chunks = chunk_output_dir()
    evaluation = evaluation_output_dir()
    audit = read_json(processed / "dataset_audit.json", {})
    dataset_config = read_json(processed / "dataset_config.json", {})
    if audit:
        st.subheader("Dataset audit")
        st.json(audit)
    else:
        st.info(
            f"No dataset audit found at `{processed / 'dataset_audit.json'}`. Run the explicit dataset pipeline; nothing is generated at app startup."
        )
    if dataset_config:
        st.subheader("Dataset processing configuration")
        st.json(dataset_config)

    evaluation_report_raw = read_json(evaluation / "evaluation_report.json", {}) if evaluation.exists() else {}
    evaluation_report: dict[str, Any] = evaluation_report_raw if isinstance(evaluation_report_raw, dict) else {}
    if evaluation_report:
        aggregate_raw = evaluation_report.get("aggregate")
        aggregate: dict[str, Any] = aggregate_raw if isinstance(aggregate_raw, dict) else {}
        n = int(aggregate.get("n", 0) or 0)
        st.markdown("#### Evaluation status")
        st.metric("Matching evaluation questions", n)
        if n == 0:
            st.info("n=0: aggregate evaluation metrics are unavailable, not zero. Strict matching limitation applies.")
        else:
            eval_cols = st.columns(5)
            for col, key in zip(
                eval_cols, ["Recall@5", "Recall@10", "MRR", "ROUGE-L", "BERTScore"]
            ):
                value = aggregate.get(key)
                col.metric(key, value if value is not None else "Unavailable")
    else:
        st.caption("Evaluation: no `evaluation_report.json`; metrics unavailable. No evaluation is run automatically.")

    artifact_rows = []
    for strategy in ("fixed_token", "sentence", "semantic"):
        p = chunks / f"{strategy}.jsonl"
        artifact_rows.append(
            {
                "artifact": strategy + ".jsonl",
                "exists": p.exists(),
                "size_bytes": p.stat().st_size if p.exists() else None,
                "location": str(p),
            }
        )
    for name in ("embedding_projection.png", "strategy_comparison.png"):
        p = chunks / name
        artifact_rows.append(
            {
                "artifact": name,
                "exists": p.exists(),
                "size_bytes": p.stat().st_size if p.exists() else None,
                "location": str(p),
            }
        )
    for name in ("evaluation_report.json", "phase3_manual_comparison.json", "phase3_manual_comparison.md"):
        p = evaluation / name
        artifact_rows.append(
            {
                "artifact": name,
                "exists": p.exists(),
                "size_bytes": p.stat().st_size if p.exists() else None,
                "location": str(p),
            }
        )
    st.dataframe(artifact_rows, width="stretch", hide_index=True)

    section_header("Pipeline readiness", "Artifact + database checks only; no ingestion or evaluation is run.")
    statuses = [
        ("Dataset prepared", (processed / "selected_abstracts.jsonl").exists(), "scripts/prepare_dataset.py"),
        (
            "Chunks generated",
            all((chunks / f"{s}.jsonl").exists() for s in ("fixed_token", "sentence", "semantic")),
            "scripts/chunker.py",
        ),
        ("Graph schema + data checked", bool(graph and graph.get("stats", {}).get("chunks")), "scripts/build_graph.py"),
        ("Vector index checked", bool(graph and graph.get("vector_index")), "GraphService.vector_index_status"),
        ("Evaluation artifact", (evaluation / "evaluation_report.json").exists(), "scripts/evaluate.py"),
    ]
    for label, ok, source in statuses:
        st.caption(f"{'✓' if ok else '—'} **{label}** · `{source}`")

    section_header(
        "Deployment readiness",
        "Independent component checks for local or Streamlit Community Cloud. The UI loading is not treated as healthy.",
    )
    require_remote = st.checkbox(
        "Require remotely accessible services (Streamlit Community Cloud check)",
        value=False,
        key="deployment_require_remote",
        help="Reject localhost/local-only URLs. It does not prove an actual cloud deployment.",
    )
    try:
        from streamlit_app.secrets import secrets_diagnostic

        secrets_state = secrets_diagnostic()
    except Exception:  # noqa: BLE001 - diagnostics must never break the page
        secrets_state = {"state": "unavailable"}
    st.caption(
        "Secrets: "
        f"**{secrets_state.get('state', 'unavailable')}** · parse error: {secrets_state.get('error_type') or 'none'} · "
        f"loaded key names: {', '.join(secrets_state.get('loaded_keys') or []) or 'none'}"
    )
    if secrets_state.get("localhost_configuration"):
        message = (
            "Localhost/local-only configuration detected for: "
            f"{', '.join(secrets_state.get('localhost_keys') or [])}. Streamlit Community Cloud cannot reach your local "
            "machine; replace with remote service URLs. Values are not displayed."
        )
        if require_remote:
            st.warning(message)
        else:
            st.caption("Local development detected. " + message)
    readiness_cols = st.columns(3)
    if readiness_cols[0].button("Run independent readiness checks", key="cloud_readiness_run", width="stretch"):
        from streamlit_app.cloud_config import deployment_readiness

        st.session_state["deployment_checks"] = deployment_readiness(require_remote=require_remote)
    if readiness_cols[1].button("Initialize embedding + verify 384", key="cloud_check_embedding", width="stretch"):
        from streamlit_app.cloud_config import check_embedding_configuration

        st.session_state["embedding_check"] = check_embedding_configuration(initialize=True)
    if readiness_cols[2].button("Test LLM live (1 token)", key="cloud_check_llm_live", width="stretch"):
        from streamlit_app.cloud_config import check_llm_live

        st.session_state["llm_live_check"] = check_llm_live()

    checks = st.session_state.get("deployment_checks") or []
    if checks:
        st.dataframe(
            [
                {
                    "Component": check.component,
                    "Status": "Ready" if check.ok else "Unavailable",
                    "Detail": check.message,
                }
                for check in checks
            ],
            width="stretch",
            hide_index=True,
        )
        for check in checks:
            with st.expander(f"{check.component} · {'Ready' if check.ok else 'Unavailable'}", expanded=False):
                st.write(check.message)
                for error in check.errors:
                    st.error(error)
                for warning in check.warnings:
                    st.warning(warning)
                if check.details:
                    st.json(check.details)
    else:
        st.caption("Run the checks to see independently reported connection, index, GDS, LLM, embedding and artifact status.")

    if st.session_state.get("embedding_check") is not None:
        _render_connection_check(st.session_state["embedding_check"])
    if st.session_state.get("llm_live_check") is not None:
        st.caption("The live check sends one minimal request and may incur a tiny provider charge; it never displays the key.")
        _render_connection_check(st.session_state["llm_live_check"])

    section_header("Generated artifacts", "Repository/persistent-storage presence only; nothing is fabricated or auto-created.")
    st.caption(
        "Community Cloud receives tracked repository files only; local Docker volumes and generated artifacts are not automatically uploaded. "
        "No startup re-ingestion. Artifact paths can point only to files packaged in the repository or persistent storage you explicitly provide."
    )
    try:
        from streamlit_app.cloud_config import generated_artifacts_status

        st.dataframe(generated_artifacts_status(), width="stretch", hide_index=True)
    except Exception as exc:  # noqa: BLE001
        st.info(f"Generated artifact check unavailable: {exc.__class__.__name__}. No artifacts are invented.")

    recent = st.session_state.get("recent_queries", [])
    section_header("Recent queries", "Session-only; no persistence was added.")
    if recent:
        for query in recent:
            st.caption(query)
    else:
        st.caption("No queries in this session. No persistence was added.")


def _clear_dashboard_caches() -> None:
    """Explicitly invalidate short-TTL reads; never clear or modify Neo4j."""
    try:
        from streamlit_app.services.graph_service import graph_stats

        graph_stats.clear()
    except Exception:  # noqa: BLE001 - cache invalidation must not affect graph data
        pass


def _render_connection_check(check) -> None:
    """Render only sanitized check fields; secrets are neither accepted nor printed."""
    if check.ok:
        st.success(check.message)
    else:
        st.error(check.message)
    for error in check.errors:
        st.caption(f"• {error}")
    for warning in check.warnings:
        st.warning(warning)

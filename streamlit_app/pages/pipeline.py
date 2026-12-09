"""Pipeline Explorer — actual configuration + generated artifacts + real DB stats."""

from __future__ import annotations

import streamlit as st

from app.core.config import get_settings
from streamlit_app.components.illustrations import render_illustration
from streamlit_app.components.navigation import page_header, section_header
from streamlit_app.config import BACKEND_ROOT, chunk_output_dir, processed_dir
from streamlit_app.services.graph_service import graph_stats

CHUNKING_DETAILS = {
    "fixed_token": {
        "name": "Fixed-token baseline",
        "description": "Consecutive tokens; exactly 100 tokens; no overlap; final incomplete chunk; ordered.",
        "parameters": {"fixed_chunk_tokens": 100, "fixed_chunk_overlap": 0},
    },
    "sentence": {
        "name": "Sentence-boundary",
        "description": "Whole sentences merged until configurable token limit; original order; final incomplete chunk.",
        "parameters": {"sentence_chunk_token_limit": None},
    },
    "semantic": {
        "name": "Semantic clustering",
        "description": "Per-article sentence embeddings; HDBSCAN or agglomerative; clusters; original order inside cluster; noise retained.",
        "parameters": {},
    },
}


def render() -> None:
    s = get_settings()
    page_header(
        "How GraphRAG Works",
        "Follow the journey from scientific literature to connected knowledge and evidence-grounded answers.",
        eyebrow="Scientific Retrieval Pipeline",
    )
    st.caption("Pipeline · Real GraphRAG pipeline structure, actual configuration + artifacts + current database readiness; no invented real-time stage execution.")
    render_illustration("pipeline", class_name="pipeline-overview")

    section_header("Pipeline stages", "Dataset preparation through evaluation; actual components, configuration and artifact status, not invented real-time execution.")
    stages = [
        (
            "Dataset preparation",
            processed_dir() / "selected_abstracts.jsonl",
            "DatasetService",
            "Reproducible scientific_papers + matching PubMedQA; no startup ingestion.",
        ),
        (
            "Text preprocessing",
            BACKEND_ROOT / "app/services/preprocessing_service.py",
            "SentenceSplitter",
            "Normalize whitespace; ordered sentence segmentation; scispacy/spaCy/regex fallback.",
        ),
        ("Chunking", chunk_output_dir(), "ChunkingService", "fixed_token · sentence · semantic; JSONL + provenance."),
        (
            "Embedding generation",
            BACKEND_ROOT / "app/services/embedding_service.py",
            "EmbeddingService",
            "all-MiniLM-L6-v2; 384; batch; CPU + accelerated fallback.",
        ),
        (
            "Entity extraction",
            BACKEND_ROOT / "app/services/entity_extraction_service.py",
            "EntityExtractionService",
            "SciSpacy/spaCy; typed entity; conservative normalization.",
        ),
        (
            "Graph construction",
            BACKEND_ROOT / "app/services/graph_service.py",
            "GraphService",
            "Article + Chunk + Entity; HAS_CHUNK + MENTIONS; MERGE; UNWIND; transactions + retry.",
        ),
        (
            "Vector indexing",
            BACKEND_ROOT / "app/services/vector_service.py",
            "VECTOR_SEARCH + vector index",
            "384-dimensional cosine vector index + query.",
        ),
        (
            "Vector retrieval",
            BACKEND_ROOT / "app/services/retrieval_service.py",
            "RetrievalService",
            "Neo4j vector query; top_k; real chunks + metadata.",
        ),
        (
            "Graph expansion",
            BACKEND_ROOT / "app/services/retrieval_service.py",
            "_expand_graph",
            "Depth-2 shared-entity; cycles + duplicate removal.",
        ),
        (
            "Score fusion",
            BACKEND_ROOT / "app/services/reranking_service.py",
            "fuse_score + rank",
            "S=alpha V + beta G; V;G;d; G=1/(1+d); output bounding.",
        ),
        (
            "Query decomposition",
            BACKEND_ROOT / "app/services/query_decomposition_service.py",
            "QueryDecompositionService",
            "Optional lightweight LLM; original + subquestions; merge + dedup; simple bypass; fallback.",
        ),
        (
            "Centrality reranking",
            BACKEND_ROOT / "app/services/graph_reranking_service.py",
            "GraphRerankingService",
            "Optional GDS PageRank/Betweenness; normalized C; S_final=lambda S+(1-lambda)C.",
        ),
        (
            "LLM generation",
            BACKEND_ROOT / "rag_pipeline.py",
            "GraphRAGPipeline.answer",
            "Bounded real evidence; article/chunk IDs; evidence-only; no fabrication; insufficient.",
        ),
        (
            "Citation verification",
            BACKEND_ROOT / "app/services/llm_service.py",
            "sanitize_citations + extract_citations",
            "Verified retrieved source IDs; unsupported explicit citations removed.",
        ),
        (
            "Evaluation",
            BACKEND_ROOT / "app/services/evaluation_service.py",
            "evaluation metrics + evaluate.py",
            "Recall@5 · Recall@10 · MRR · ROUGE-L · BERTScore; honest n=0.",
        ),
    ]
    for i, (name, location, component, description) in enumerate(stages, 1):
        exists = location.exists() if isinstance(location, type(BACKEND_ROOT)) else bool(location)
        with st.expander(f"{i}. {name}", expanded=i <= 4):
            st.markdown(f"**Component:** `{component}`")
            st.write(description)
            if isinstance(location, type(BACKEND_ROOT)):
                st.caption(f"Location: `{location}`")
            st.caption(
                "Source/module available"
                if exists
                else "Expected generated/source location currently absent; no processing is claimed."
            )

    section_header("Retrieval + scoring", "Retrieval fusion, graph relevance, depth, output caps, and optional centrality reranking.")
    st.latex(r"S(c)=\alpha V(c)+\beta G(c)")
    st.latex(r"G(c)=\frac{1}{1+d(c)};\qquad V(c)=\mathrm{clamp}\left(\frac{\cos(q,c)+1}{2},0,1\right)")
    st.latex(r"S_{\mathrm{final}}(c)=\lambda S_{\mathrm{retrieval}}(c)+(1-\lambda)C(c)")
    st.json(
        {
            "alpha": s.fusion_alpha,
            "beta": s.fusion_beta,
            "alpha_plus_beta": s.fusion_alpha + s.fusion_beta,
            "lambda": s.centrality_lambda,
            "graph_expansion_depth": s.graph_expansion_depth,
            "retrieval_top_k": s.retrieval_top_k,
            "retrieved_chunks_to_llm": "top_k",
            "final_cap": "max(top_k,10)",
            "vector_similarity_function": "cosine",
            "embedding_dimension": s.embedding_dimension,
            "centrality_algorithm": s.centrality_algorithm,
            "available_alternative": "betweenness",
        }
    )
    if abs(s.fusion_alpha + s.fusion_beta - 1) > 1e-6:
        st.warning(
            "Configured FUSION_ALPHA + FUSION_BETA is not 1; retrieval will reject it. No automatic silent rescaling."
        )

    section_header("Chunking strategies", "Three supported ingestion chunkers; no re-ingestion is run from this page.")
    strategy = st.radio(
        "Inspect configured chunking strategy",
        list(CHUNKING_DETAILS),
        index=list(CHUNKING_DETAILS).index(s.chunking_strategy) if s.chunking_strategy in CHUNKING_DETAILS else 0,
        key="pipeline_chunk_strategy",
        horizontal=True,
    )
    details = CHUNKING_DETAILS[strategy]
    st.markdown(f"**{details['name']}** — {details['description']}")
    actual_params = {
        "fixed_chunk_tokens": s.fixed_chunk_tokens,
        "fixed_chunk_overlap": s.fixed_chunk_overlap,
        "sentence_chunk_token_limit": s.sentence_chunk_token_limit,
        "semantic_min_cluster_size": s.semantic_min_cluster_size,
        "semantic_min_samples": s.semantic_min_samples,
        "semantic_cluster_selection_epsilon": s.semantic_cluster_selection_epsilon,
        "semantic_clusterer": s.semantic_clusterer,
        "semantic_novelty_handling": s.semantic_novelty_handling,
        "semantic_n_clusters": s.semantic_n_clusters,
        "agglomerative_available": s.semantic_clusterer == "agglomerative",
    }
    st.json(actual_params)
    st.info(
        "Fixed baseline documented values are **100 tokens / no overlap**. Sentence-boundary uses a separate configurable limit (256 by default), not 100. Noise is retained, not silently discarded."
    )

    section_header("Chunk outputs + visualization", "Generated JSONL + provenance sidecars and real embedding visualizations when explicitly created.")
    chunk_dir = chunk_output_dir()
    generated = []
    for name in ("fixed_token", "sentence", "semantic"):
        for suffix in (".jsonl", ".provenance.jsonl"):
            p = chunk_dir / f"{name}{suffix}"
            generated.append(
                {"file": p.name, "exists": p.exists(), "size_bytes": p.stat().st_size if p.exists() else None}
            )
    st.dataframe(generated, width="stretch", hide_index=True)
    for plot in ("embedding_projection.png", "strategy_comparison.png"):
        p = chunk_dir / plot
        if p.exists():
            st.image(str(p), caption=plot + " — generated from real embeddings")
        else:
            st.info(f"`{plot}` not generated. Run `scripts/visualize_chunks.py` explicitly; no placeholder chart.")

    section_header("Real graph state", "Current Neo4j counts, embeddings + vector-index status; no synthetic counts.")
    try:
        graph = graph_stats()
    except Exception as exc:  # noqa: BLE001
        st.error(f"Neo4j checks failed: {exc.__class__.__name__}. No zero-count substitute is shown.")
    else:
        st.json(graph)
    section_header("Explicit offline commands", "Copy + run separately only when you intend to process data; this page runs nothing.")
    st.code(
        """cd backend
source .venv/bin/activate
python scripts/download_dataset.py
python scripts/prepare_dataset.py
python scripts/chunker.py --strategy all
python scripts/visualize_chunks.py
python scripts/build_graph.py --chunks-name semantic
python scripts/manual_comparison.py
python scripts/evaluate.py""",
        language="bash",
    )
    st.caption(
        "No button on this page runs ingestion, schema changes, reset, reingestion, evaluation, or downloads. Source artifacts shown only when already generated."
    )

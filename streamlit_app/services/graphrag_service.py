"""Thin Streamlit adapter. Reuses existing GraphRAG services; no retrieval reimplementation."""

from __future__ import annotations

import asyncio
from typing import Any

import streamlit as st

from app.models.generation import GenerationResponse
from app.models.retrieval import RetrievalResponse
from app.repositories.neo4j_repository import Neo4jRepository
from app.services.embedding_service import embedding_service
from rag_pipeline import GraphRAGPipeline


@st.cache_resource(show_spinner=False)
def get_pipeline() -> GraphRAGPipeline:
    """Reuse cached pipeline, Neo4j driver, provider, and embedding model; no ingestion."""
    return GraphRAGPipeline()


@st.cache_resource(show_spinner=False)
def get_repo() -> Neo4jRepository:
    return Neo4jRepository()


def answer_question(
    question: str,
    *,
    top_k: int = 5,
    expand_graph: bool = True,
    decompose: bool = False,
    graph_rerank: bool = False,
) -> GenerationResponse:
    """Call unchanged GraphRAGPipeline.answer; all citation + scoring checks remain backend-owned."""
    return asyncio.run(
        get_pipeline().answer(
            question,
            top_k=top_k,
            expand_graph=expand_graph,
            decompose=decompose,
            graph_rerank=graph_rerank,
        )
    )


def retrieve_question(query: str, *, top_k: int = 5, expand_graph: bool = True) -> RetrievalResponse:
    return get_pipeline().retrieve(query, top_k=top_k, expand_graph=expand_graph)


def embedding_status() -> dict[str, Any]:
    from app.core.config import get_settings

    settings = get_settings()
    return {
        "loaded": embedding_service.is_loaded(),
        "state": embedding_service.state(),
        "last_error_type": embedding_service.last_error_type(),
        "model": embedding_service.model_name,
        "configured_model": settings.embedding_model,
        "dimension": embedding_service.dimension,
        "vector_index_name": settings.vector_index_name,
        "threshold": settings.semantic_similarity_threshold,
    }

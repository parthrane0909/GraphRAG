"""Application configuration via pydantic-settings. No secrets in code."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Environment-driven settings. `.env` is loaded if present; env vars win."""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "GraphRAG for Scientific Literature"
    app_env: str = "development"
    app_debug: bool = True
    log_level: str = "INFO"
    host: str = "127.0.0.1"
    port: int = 8010
    cors_origins: str = "http://localhost:5185,http://localhost:4173,http://localhost:5173"

    # Reproducibility
    random_seed: int = 42
    dataset_sample_size: int = 5000
    eval_sample_size: int = 200

    # Neo4j
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = Field(default="", repr=False)
    neo4j_database: str = "neo4j"
    neo4j_batch_size: int = 500
    neo4j_max_retry: int = 3

    # Vector
    embedding_dimension: int = 384
    vector_index_name: str = "chunk_embedding_index"
    semantic_similarity_threshold: float = 0.85

    # Embeddings
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_batch_size: int = 64

    # Scientific NLP
    scispacy_sentence_model: str = "en_core_sci_sm"
    scispacy_ner_model: str = "en_ner_bionlp13cg_md"
    spacy_fallback_model: str = "en_core_web_sm"

    # LLM
    llm_provider: str = "local"  # openai | local
    llm_model: str = "qwen2.5:0.5b"
    llm_decomposition_model: str | None = "qwen2.5:0.5b"
    llm_temperature: float = 0.0
    llm_max_tokens: int = 1024
    llm_timeout_seconds: float = 120.0
    openai_api_key: str = Field(default="", repr=False)
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    local_llm_base_url: str = "http://localhost:11434/v1"
    local_llm_model: str = "qwen2.5:0.5b"
    local_llm_api_key: str = Field(default="not-needed", repr=False)

    # Chunking
    fixed_chunk_tokens: int = 100
    fixed_chunk_overlap: int = 0
    sentence_chunk_token_limit: int = 256
    semantic_min_cluster_size: int = 2
    semantic_min_samples: int | None = 1
    semantic_cluster_selection_epsilon: float = 0.0
    semantic_clusterer: str = "hdbscan"  # hdbscan | agglomerative
    semantic_novelty_handling: str = "singleton"  # noise retained
    semantic_n_clusters: int | None = None
    chunking_strategy: str = "semantic"

    # Retrieval fusion
    retrieval_top_k: int = 5
    graph_expansion_depth: int = 2
    fusion_alpha: float = 0.7
    fusion_beta: float = 0.3
    centrality_lambda: float = 0.7
    centrality_algorithm: str = "pagerank"
    graph_expand: bool = True

    # Dataset
    scientific_papers_dataset: str = "alexaapo/scientific_papers"
    scientific_papers_subset: str = "pubmed"
    pubmedqa_dataset: str = "pubmed_qa"
    pubmedqa_subset: str = "pqa_labeled"
    data_dir: Path = BACKEND_ROOT / "data"
    chunk_output_dir: Path = BACKEND_ROOT / "data" / "chunks"
    eval_output_dir: Path = BACKEND_ROOT / "data" / "evaluation"

    @field_validator("semantic_n_clusters", "semantic_min_samples", "llm_decomposition_model", mode="before")
    @classmethod
    def _empty_to_none(cls, v: object) -> object:
        if isinstance(v, str) and v.strip() == "":
            return None
        return v

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def effective_local_model(self) -> str:
        return self.local_llm_model or self.llm_model

    def effective_decomposition_model(self) -> str:
        return self.llm_decomposition_model or self.llm_model


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()

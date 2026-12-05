# Architecture — GraphRAG for Scientific Literature

## Overview

Modular monolith. FastAPI backend + Vue 3 frontend + Neo4j graph + pluggable LLM. No microservices,
no extra databases/brokers. Five phases preserved.

```
┌────────────────────────────────────────────────────────────────────────────┐
│ Frontend (Vue 3 + TS + Vite + Tailwind + Pinia + Router + Axios + motion-v  │
│           + Cytoscape.js)  ── /api proxy ──►                                │
└────────────────────────────────────────────────────────────────────────────┘
                                   │ REST /api/v1
┌──────────────────────────────────▼───────────────────────────────────────┐
│ FastAPI (Pydantic v2)                                                     │
│  routes → services → repositories/providers                              │
│  core: config · logging · exceptions                                     │
└───────┬───────────────────────┬───────────────────────┬──────────────────┘
        │                       │                       │
   Embeddings            Neo4j Repository          LLM Provider
   sentence-transformers  (neo4j driver,           base → openai | local
   all-MiniLM-L6-v2 384    UNWIND batches,         (Ollama/TGI/OpenAI,
                           retry, MERGE)            env credentials)
                                │
                        ┌───────▼────────┐
                        │ Neo4j 5.26     │
                        │ + APOC + GDS   │
                        │ vector index   │
                        └────────────────┘
```

## Backend modules

- `app/core` — settings (pydantic-settings, no secrets in code), sanitized logging, domain
  exceptions + consistent error envelope.
- `app/api/routes` — health, status, ingestion, chunking, graph, retrieval, generation, evaluation.
- `app/schemas` — Pydantic v2 request/response contracts.
- `app/models` — Article, Chunk, Entity, RetrievalResponse, GenerationResponse.
- `app/services`:
  - `dataset_service` — scientific_papers[pubmed] + PubMedQA[pqa_labeled], reproducible 5000 sample,
    matching filter, audit, no fabrication, documented mirror fallback.
  - `preprocessing_service` — whitespace + sentence splitting (scispacy→spacy→regex).
  - `chunking_service` — fixed-token(100,0) / sentence / semantic (HDBSCAN + agglomerative), noise kept.
  - `embedding_service` — all-MiniLM-L6-v2, batch, cache, dim-384 validation, retry.
  - `entity_extraction_service` — scispacy typed NER, conservative normalization, fallback.
  - `graph_service` + `vector_service` — schema, constraints, vector index, UNWIND ingest, SEMANTIC_SIMILAR>0.85.
  - `retrieval_service` — `retrieve(query, top_k=5, expand_graph=True)`, depth-2, dedup, contract, failure.
  - `reranking_service` — S=αV+βG, G=1/(1+d), normalization.
  - `graph_reranking_service` — Neo4j GDS projection, PageRank/Betweenness, S_final=λS+(1-λ)C.
  - `llm_service` + `providers.llm` — provider abstraction, grounded prompt, citations.
  - `query_decomposition_service` — lightweight-LLM multi-hop decomposition; safe fallback; simple path kept.
  - `evaluation_service` — Recall@k, MRR, ROUGE-L, BERTScore, aggregation, gold mapping.
  - `visualization_service` — UMAP/t-SNE projection, cluster coloring, strategy comparison.
- `app/repositories.neo4j_repository` — driver, retry transient, batched UNWIND tx, safe logging.
- `rag_pipeline.py` — **deliverable**: `retrieve(...)` + `answer(...)` + `GraphRAGPipeline`.
- `scripts` — download_dataset, prepare_dataset, chunker, build_graph, visualize_chunks, evaluate,
  manual_comparison, install_models.

## Frontend modules

- `views` — Landing, Dashboard, Query(Ask), KnowledgeGraph, Pipeline, Evaluation, Dataset, NotFound.
- `components` — layout (AppShell, ThemeToggle), common (Reveal→motion-v, AnimatedCounter), graph
  (KnowledgeGraph→Cytoscape), visualization (ScientificGraphDemo, PipelineSteps), ui.
- `stores` (Pinia) — theme (light/dark, extracted tokens), status (graph/status/recent queries).
- `services` — api (Axios `/api/v1`), graphModel (retrieval→subgraph builder).
- `router`, `types`, `styles/tokens.css`, `animations`.
- Design system extracted from reference (Aspekta + DM Mono; palette; 28px radius; hairlines;
  light/dark). **Not** sales content.

## Data flow

scientific_papers[pubmed] → reproducible 5000 sample → (3 chunk strategies) → all-MiniLM-L6-v2 (384)
→ Neo4j Article/Chunk/Entity + MENTIONS + SEMANTIC_SIMILAR(>0.85) + vector index →
query embed → vector top-k → depth-2 MENTIONS expansion → dedup → S=αV+βG → (optional GDS centrality
S_final) → (optional query decomposition merge) → grounded LLM (evidence-only + citations) →
frontend evidence + interactive subgraph. PubMedQA[pqa_labeled] → matching → evaluation.

## Reliability

- Neo4j transient retry; `MERGE` idempotency; uniqueness constraints; transaction-safe writes.
- Graph-expansion failure → preserve vector results + `FAILED` status (never silent success).
- LLM failure → `LLMProviderError`; insufficient evidence → explicit; no fabrication.
- Embedding dim validation; missing dataset records tolerated + audited.
- Pydantic validation; consistent `{error:{code,message,detail}}`.

## Reproducibility

Seed=42; recorded model + dataset + config; stable IDs; pinned deps; saved artifacts; honest reporting.

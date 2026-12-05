# API — `/api/v1`

FastAPI OpenAPI at `/docs` and `/openapi.json`. Pydantic v2. Consistent error envelope
`{ "error": { "code", "message", "detail" } }`. Validation errors → 422. Domain errors map to
appropriate status (503 Neo4j, 502 LLM/dataset/embedding, 404, 500).

| Method | Path | Request | Response |
|--------|------|---------|----------|
| GET | `/api/v1/health` | — | `{status, app, env}` |
| GET | `/api/v1/status` | — | readiness: Neo4j, embedding, LLM, threshold, chunking |
| POST | `/api/v1/datasets/prepare` | `{sample_size?, seed?}` | `{selected_abstract_count, matching_qa_record_count, audit}` |
| POST | `/api/v1/chunking/run` | `{strategy, sample_size?, clusterer?, n_clusters?}` | `{counts}` |
| GET | `/api/v1/chunks` | `?strategy&article_id&limit&offset` | `{total, items[]}` |
| POST | `/api/v1/graph/ingest` | `{chunks_name, batch_size?, reset?, skip_similarity?}` | `{status, stats}` (full ingestion via `scripts/build_graph.py`) |
| GET | `/api/v1/graph/stats` | — | `{stats, embeddings, vector_index}` |
| GET | `/api/v1/graph/subgraph` | `?chunk_id&limit` | `{chunk_id, subgraph}` |
| POST | `/api/v1/retrieval/query` | `{query, top_k=5, expand_graph=true, alpha?, beta?}` | `RetrievalResponse` |
| POST | `/api/v1/generation/answer` | `{question, top_k=5, expand_graph=true, decompose=false, graph_rerank=false}` | `GenerationResponse` |
| POST | `/api/v1/query/decompose` | `{question, force?}` | `{original_question, complex, subquestions}` |
| POST | `/api/v1/evaluation/run` | `{limit?, baseline?, baseline_disable_expand?, skip_bertscore?}` | `{aggregate, n}` |
| GET | `/api/v1/evaluation/results` | — | `{artifacts}` |

### RetrievalResponse
`query, top_k, expand_graph, alpha, beta, initial_vector_results[], graph_expanded_results[],
final_ranked_chunks[], source_article_ids[], chunk_ids[], graph_expansion_status
(DISABLED|SUCCESS|EMPTY|FAILED), graph_expansion_error, subqueries?`
Chunk: `chunk_id, article_id, text, similarity_score, graph_relevance, graph_distance, score, source, centrality?, final_score?`

### GenerationResponse
`question, answer, citations[], source_article_ids[], chunk_ids[], evidence_count,
insufficient_evidence, model, provider, graph_expansion_status, subqueries?`

### Long-running
Dataset prep, chunking, graph ingestion, evaluation are heavy. The HTTP handlers run them, but the
recommended production path is `scripts/*` (job execution) to avoid request timeouts; an in-process
background job pattern is used (no distributed broker).

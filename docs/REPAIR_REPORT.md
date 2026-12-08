# Repair Report — 2026-12-08

## Scope honored

No Neo4j data deleted; no Docker volume destroyed; no DB drop/recreate; no reingestion; no model/dimension change; no existing `.env` overwritten; no other project modified; no Git history rewritten; no secrets staged. One additive migration `SET c.article_id` on existing Chunk nodes; schema `MERGE` extended for future ingestion. Conflicting Nidaan service on port 8000 was identified, not killed.

## Files changed / created

### Backend
- `backend/app/api/routes/graph.py` — accurate bounded Article/Chunk/Entity + HAS_CHUNK/MENTIONS/SEMANTIC_SIMILAR subgraph; real sample; `/graph/chunks`; optional `chunk_id`; honest empty/not-found; article metadata when present.
- `backend/app/api/routes/status.py` — independent API/Neo4j/embedding/LLM checks; connected/degraded/offline; timeout; Ollama inventory; no secrets; OpenAI checks credentials presence not falsely claims live.
- `backend/app/api/routes/retrieval.py` / `generation.py` — consistent Pydantic contracts; safe errors.
- `backend/app/main.py` — no silent `ImportError` hiding routers.
- `backend/app/models/retrieval.py` — `article_title`, `article_pub_date`; retrieval `RetrievalResponse`.
- `backend/app/models/generation.py` — `retrieval` returned for single retrieval pass; verified `AnswerCitation`.
- `backend/app/services/vector_service.py` — retrieve `article_id`, title/pub_date via `Article-[:HAS_CHUNK]->Chunk`.
- `backend/app/services/retrieval_service.py` — article ID coalescing on seed + hop1 + hop2; query blank check; cleanup; preserved scoring + depth + thresholds; source IDs; metadata.
- `backend/app/services/graph_service.py` — write `Chunk.article_id`; correct `MERGE`.
- `backend/app/services/llm_service.py` — `sanitize_citations`, verified `[article::chunk]`, map verified numeric/short references, remove unsupported explicit citations; accurate doc.
- `backend/rag_pipeline.py` — return `retrieval`; no frontend duplicate retrieval; retrieval view updates for graph rerank + query decomposition; no evidence; cleanup.
- `backend/app/services/embedding_service.py` — accelerated + CPU device selection; CPU retry; actionable errors; no reinit.
- `backend/app/schemas/requests.py` — reject whitespace-only query/question; existing bounds retained.
- `backend/app/core/exceptions.py` — sanitize API + logs; no rejected input echo; safe unhandled details only in debug; consistent envelopes.
- `backend/requirements.txt` — `umap-learn==0.5.12`; NumPy 1.26.4 + SciSpacy retained; all-MiniLM + dims unchanged.

### Frontend
- `frontend/src/views/QueryView.vue` — full scientific research assistant redesign; single backend request; advanced; validation; Enter/Shift+Enter; duplicate prevention; loading/error/empty/retry; suggestions; answer + verified citations + sources + evidence + scores + graph + subquestions + source titles/date when available; responsive.
- `frontend/src/views/KnowledgeGraphView.vue` — auto sample; real chunk search + select; explore; inspector; node + relationship; responsive; states; retry.
- `frontend/src/components/graph/KnowledgeGraph.vue` — safe Cytoscape render/destroy; `renderVersion`; layout after dimensions; resize/fit; pan/zoom; node + edge; hover; selection; highlight; expansion; reset; legend. No synthetic graph.
- `frontend/src/services/graphModel.ts` — existing bounded builder retained.
- `frontend/src/services/api.ts` — `searchChunks`; accurate `graphSubgraph`; `retrieval` type; no auth; single `answer` path.
- `frontend/src/services/errors.ts` — actionable safe `apiErrorMessage`; wrong-backend/401; network; 422; 502; 503; backend `detail`; no raw Axios.
- `frontend/src/stores/status.ts` + `components/layout/AppShell.vue` + `DashboardView.vue` — separate checks; checking/connected/degraded/offline; polling; no false online; real metrics; errors.
- `frontend/src/components/common/Reveal.vue`, `main.css`, `ScientificGraphDemo.vue`, `AppShell` — restrained consistent motion; reduced motion; no blur; correct listener removal; no competing transforms; smooth.
- `frontend/src/types/index.ts`; `frontend/package.json` + lock; Node 20 pinned test utils.
- `frontend/index.html` + `public/favicon.svg`.
- `frontend/vite.config.ts` — `VITE_API_TARGET`.
- `frontend/.env.example`.
- Frontend unit tests rewritten/added for Ask; added graph backend integration etc.

### Infrastructure / docs
- `docker-compose.yml` — remove hard-coded fallback DB password; require `NEO4J_PASSWORD`; keep APOC+GDS; persistent; Ollama profile. Existing running infra untouched.
- `.env.example`, `backend/.env.example`, `.gitignore`, `.python-version`.
- `README.md` — correct backend + frontend `.env`; matching `NEO4J_PASSWORD`; `VITE_API_TARGET`; strict port; port-8000/5173 conflict; **HTTP 401 is wrong-backend/authentication targeting, GraphRAG has none**; Ollama host vs container; Docker; setup + troubleshooting.
- `docs/AUDIT_REPORT.md`, `docs/REPAIR_REPORT.md`, root + `docs/FINAL_REPORT`, this report.
- Real evaluation artifact `backend/data/evaluation/evaluation_report.json` remains honestly `n=0`; no metrics invented.

## Root causes confirmed vs not confirmed

See `docs/AUDIT_REPORT.md`. In short:
1. **Confirmed 401:** wrong service on port 8000 in shared env; GraphRAG source has no auth; GraphRAG + correct target verified. No auth checks removed.
2. **Confirmed blank graph:** no initial sample, no search, incorrect `related`→`SEMANTIC_SIMILAR`, lossy Cypher, response mapping mismatch, Cytoscape lifecycle/dimension, no `Chunk.article_id`.
3. **Confirmed source traceability:** `Chunk.article_id` absent; repaired + backfilled + retrieval coalescing.
4. **Confirmed citation integrity:** unsupported `article::chunk` not removed; repaired.
5. **Confirmed rendering performance:** repeated retrieval + re-render; frontend duplicate retrieval removed; renders bounded.
6. **Confirmed dependency conflict:** UMAP/NumPy; downgraded only UMAP; clean pip dry-run + test.
7. **Confirmed resource cleanup + router silent failure**; repaired.
8. **Confirmed CPU fallback** implemented; CPU-only hardware not tested.

## Repairs verification per check

- **FastAPI startup** real.
- **Health/status** real + tests.
- **Neo4j** actual 5,000 + 10,635 + 14,736 + 10,635 + 39,882 + 2,779; embeddings 10,635/10,635; dim 384; vector ONLINE; APOC + GDS version.
- **Embedding** real model + encode + dims; CPU retry test; no model change.
- **Ollama** `/api/tags`, `qwen2.5:0.5b`, `/v1/chat/completions`, real full GraphRAG.
- **Retrieval** expand true/false; topK; score contract; source IDs; real; query decomposition; centrality; no regressions.
- **Generation** real answer; citation integrity; insufficient; provider failure; no fabrication.
- **Knowledge graph** auto sample + query accuracy + no dangling + rendering pixels + console + interactions + responsive + dark.
- **All pages** render + API + honest empty + console + nav + responsive.
- **Quality gates** see root `FINAL_REPORT.md`.

# Complete Project Audit — GraphRAG Science

**Audit date:** 2026-12-08  
**Repository:** `/home/parthrane/Parth/Internship/GraphRAG`  
**Branch:** `main`  
**Method:** full repository reconnaissance; source + tests + configuration + live Neo4j + live Ollama + real FastAPI + real Vue + headless Chrome + API traces. No graph data was deleted or reingested; one non-destructive backfill added `Chunk.article_id` to existing nodes. No user `.env` was overwritten. No other project (including a conflicting Nidaan service on port 8000) was modified.

## Reconnaissance inventory

- Reviewed `README.md`, `REQUIREMENTS.md`, `PLAN.md`, `docs/FINAL_REPORT.md`, prior reports, `.gitignore`, `.env.example`, `backend/.env.example`, `backend/.env` key names only, `docker-compose.yml`, FastAPI configuration + all routers + services + retrieval + embedding + graph + LLM + retrieval fusion + query decomposition + centrality + schemas + repository + tests, and every Vue page + API client + store + router + graph component + animation + `package.json` + lockfile + `requirements.txt` + `backend/ruff.toml` + `backend/mypy.ini` + `frontend` build config + Git status/history.
- Existing implementation is a modular FastAPI + Vue 3 + Neo4j GraphRAG; no relational database; no separate frontend auth; Axios base `/api/v1`; Vite `/api` proxy.
- Real services checked: `graphrag-neo4j`, `graphrag-ollama`, `qwen2.5:0.5b`, `chunk_embedding_index`, live graph counts, Ollama `/api/tags`, Ollama chat completion, GraphRAG on an unused port + Vite on an unused port, Chrome console/network/render checks, light/dark, mobile viewport.
- Original claimed infrastructure must be **revalidated**, not assumed. This audit records currently verified results in `docs/REPAIR_REPORT.md`.

## Confirmed defects — findings, causes, repairs

Severity: **Critical** breaks core workflow; **High** loses correctness/traceability/reliability; **Medium** UX/performance; **Low** hygiene.

### Problem A — Ask page HTTP 401

**Finding A1 — request routed to another application.**  
**Severity:** Critical.  
**Reproduction (actual current environment):** `GET http://127.0.0.1:8000/api/v1/health`, `/api/v1/status`, `/api/v1/graph/stats`, `POST /api/v1/retrieval/query`, `POST /api/v1/generation/answer` → **HTTP 401** `{"detail":"Authentication required"}`.  
**Evidence:** port 8000 listening process working directory `/home/parthrane/Parth/Internship/Nidaan/backend`; response shape is not GraphRAG `{"error":...}`. A clean GraphRAG instance on port 8010 returns HTTP 200 for `/api/v1/health`, `/api/v1/status`, `/api/v1/graph/stats`, retrieval, and generation.  
**Root cause:** GraphRAG Vite `/api` proxies to `localhost:8000` by default, and backend startup on 8000 fails/is skipped because an unrelated service owns the port; requests are answered by that service, whose authentication returns 401. **Not a GraphRAG authentication failure.** Frontend currently loaded on port 5173 may likewise belong to another project in this shared environment.  
**Repair:** retain security; add `VITE_API_TARGET` override; `apiErrorMessage` diagnoses wrong backend / authentication confusion; docs troubleshooting + `strictPort` recommendation; `.env` ports. **No auth disabled.**  
**Verification:** `Authorization: Bearer invalid` against GraphRAG returns 200; malformed GraphRAG request returns 422, not 401; correct GraphRAG + Vite proxy + Ollama + Neo4j returns answer + evidence; regression tests.  
**Remaining user action in this shared environment:** stop the conflicting service yourself or run GraphRAG backend on a free port + set `VITE_API_TARGET`, and run Vite on a free `strictPort`. We did not kill/stop Nidaan.

### Request lifecycle audit (A)

- Vue `QueryView.submit` → `apiClient.answer`; suggestions; retry; payload `question,top_k,expand_graph,decompose,graph_rerank`.
- Axios instance only `baseURL='/api/v1'`, `timeout`; **no Authorization/token interceptor**; no malformed header; no accidental credentials.
- Vite `/api` → `VITE_API_TARGET || http://localhost:8000`; `changeOrigin`; no Vite auth.
- FastAPI only `CORSMiddleware`; **no authentication middleware/dependency**; no router-level `Depends`; `/api/v1/generation/answer` prefix correct; Pydantic `GenerationAnswerRequest`; no payload mismatch for required `question`; query non-empty/max length + top_k bounds.
- **No HTTP 401 emitted by GraphRAG source.** `401` therefore comes from a conflicting proxy target/backend or external LLM? LLM failure maps `502`, never `401`, by GraphRAG `LLMProviderError`. **Upstream Ollama 401 would not pass through as HTTP 401**; it would be wrapped `502`; actual Ollama inventory returns 200.
- CORS irrelevant when Vite proxy returns upstream 401; no secrets forwarded; no hard-coded token.
- Retrieval service uses real Neo4j + real embeddings; vector query returns real chunks; context assembly uses top_k real chunks; Ollama OpenAI-compatible `/v1/chat/completions`; provider payload `model`, `messages`, `temperature`, `max_tokens`; non-streaming; no streaming assumption; response `.choices[0].message.content`; errors wrapped.
- Consistent error envelope; raw Axios `message` replaced; backend `detail` sanitized; secrets removed; logs sanitized; FastAPI rejected input not echoed.
- **401 root cause supported by reproducible request traces + process/port evidence + clean-instance comparison.** No claim that GraphRAG authentication needs a token.

### Problem B — Knowledge Graph blank

**Finding B1 — no initial data path.** `/graph/subgraph` required `chunk_id`; UI starts empty; only way to obtain IDs was external. **Repaired:** auto sample real connected Chunk on mount + `/graph/subgraph` optional `chunk_id` + `_sample_chunk_id`.  
**Finding B2 — incorrect relationship mapping.** Backend `related` means shared-entity expansion, **not** `SEMANTIC_SIMILAR`; old UI rendered it as `SEMANTIC_SIMILAR`. **Repaired:** separate `MENTIONS`, shared-entity `MENTIONS`, `SEMANTIC_SIMILAR`, `HAS_CHUNK`, accurate `source/target`, score.  
**Finding B3 — lossy Cypher.** `WITH ... LIMIT` truncation before aggregation; `chunk` vs `chunk_id`; missing actual `Article` match (article ID on `Chunk`); no SEMANTIC_SIMILAR query; insufficient relationship details; wrong empty message. **Repaired:** bounded per-section queries; accurate Article/Chunk/Entity; title/pub_date when available; no dangling emitted edges; explicit not-found/empty.  
**Finding B4 — Cytoscape lifecycle.** Re-render on any prop change did not destroy old instance; no render token; container measured before layout; no `resize`; no `ResizeObserver`; no fit-after-layout; weak reset; no edge event/inspector. **Repaired:** `renderVersion`, `destroy`, re-render safe, nextTick, measured re-fit, `ResizeObserver`, pan/zoom/fit/reset, node + edge selection, hover, expansion + centrality fields, bounded graph.  
**Finding B5 — search/inspector.** Added `/graph/chunks`, suggestions, real chunk ID search, node/relationship inspector. **Finding B6 — responsive.** responsive grid + mobile + full-width controls. **Loading/error/empty** real states.  
**Finding B7 — Chunk `article_id`.** Confirmed actual nodes had only `chunk_id,text,embedding`; `Chunk.article_id` was read but never inserted. **Repaired `MERGE_CHUNK`, retrieval `coalesce`, backfilled all 10,635 existing nodes.** Source article IDs + titles where available restored.  
**Finding B8 — favicon.** Browser 404 `/favicon.ico`; added `favicon.svg`.  
**Verification:** actual `_subgraph_for_chunk` output has Article + Chunk + Entity + HAS_CHUNK + MENTIONS, zero dangling; `SEMANTIC_SIMILAR` query implemented + verified construction from live DB; search returns real suggestion; Chrome canvas non-transparent pixels + no console/network errors; accurate tests. No fabricated node/edge/count/scientific claim.

### Problem C — Backend reliability

**Finding C1:** `_register_feature_routers` wrapped all imports in `try/except ImportError: pass`, silently hiding router failures. **Repaired:** direct registration; broken imports fail loudly.  
**Finding C2:** verify actual Neo4j URI/user/database/credentials; env-driven; no secrets in logs/API. Real `verify_connectivity`, real reads/writes (non-destructive test + backfill); database `neo4j`; driver per operation + `close`, retry transient; `MERGE`; constraints; safe Cypher params. **Finding:** per-request driver means no shared pool reuse; measured not flagged as correctness. No change made absent measured need. No DB drop/recreate.  
**Finding C3:** vector index `chunk_embedding_index`, dims 384, cosine, ONLINE; no invalid/missing embeddings; no schema change. Query uses `db.index.vector.queryNodes`.  
**Finding C4:** `all-MiniLM-L6-v2`; 384; same query/document model; query + doc preprocessing shared; cosine independently checks norm; outputs normally normalized; chunks raw stored but Neo4j + `_cosine` cosine normalization means consistent; **no dimension change.** CPU + CUDA device selection; CPU retry on accelerated load/runtime; load once; errors wrapped; verified CPU-capable packages. We verified currently `cuda:0`, not CPU hardware; CPU fallback implemented + `_preferred_device`, tested code, **CPU-only hardware not separately tested**.  
**Finding C5:** Ollama base URL from env; currently `localhost:11434/v1`, appropriate because backend runs on host; Docker backend would require `http://ollama:11434/v1` + compose network; **Docker Compose `llm` profile + `ollama` service**; no incorrect Docker-host assumption. Model `qwen2.5:0.5b`; Ollama `/api/tags` has model; direct Ollama chat test 200; full GraphRAG real test 200.  
**Finding C6:** Neo4j `article_id`, title, pub_date handling; missing title/date honestly null + audit; no fabrication. 

### Problem D — retrieval-to-generation

- Real `retrieve(query,top_k=5,expand_graph=True)`.
- Vector results real + valid score; `similarity_score`, `graph_relevance`, `graph_distance`, `score`, source; no invalid numeric output in tests; actual source IDs + chunk IDs + titles where available.
- Depth-2 `(:Chunk)-[:MENTIONS]->(:Entity)<-[:MENTIONS]-(:Chunk)`; hop1 + hop2; `exclude`, seen set, dedup; **max raw entity-to-chunk pattern count is depth-2; no entity-degree cutoff**; no undocumented threshold changed; **SEMANTIC_SIMILAR threshold remains strictly >0.85**; no change embeddings. 
- `S=alpha V + beta G`, G=1/(1+d), V normalized `(cos+1)/2`, alpha=.7 beta=.3; validation sum=1; **no invented tuning**. expand on/off tested; real Phase-3 on/off artifact exists. 
- Query decomposition independently tested; simple not forced; original preserved; max 4; LLM failure falls back basic; per-subquestion retrieval + original + merge/dedup; original query `retrieval_view`. Centrality independently tested real PageRank + Betweenness + S_final; lambda=.7; normalization; no replacement. 
- **Frontend retrieval called twice**; `GraphRAGPipeline.answer` internally retrieves again. **Confirmed performance issue.** Repaired frontend to make only `/generation/answer`, backend returns `retrieval` used. Halves Ask retrieval workload. `retrievalQuery` remains available for standalone retrieval. 
- **Expansion volume measured.** `expanded` can contain thousands of real depth-2 shared-entity chunks (e.g. 8,161) because no entity-degree cutoff is permitted; response `graph_expanded_results` can be large. `final_ranked_chunks` and actual LLM evidence are bounded (`max(top_k,10)` / `top_k`); visualization renders a bounded subgraph. No fabricated pruning introduced. 
- **Citation defects.** `extract_citations` checked references but didn't verify/remove hallucinated `article_id::chunk_id`. **Repaired `sanitize_citations`:** remove explicit `article::chunk` not in evidence; retain verified; map verified `[chunk_id]`, `[1]`, etc. to verified `[article_id::chunk_id]`; reject `[999]`; `citations` built only from verified evidence; sources/chunks separately list actual evidence; prompt requires evidence-only + no fabrication + insufficient + evidence vs inference. No claim that a small LLM's prose can't contain unsupported scientific claims; explicit citation integrity verified + output honesty relies on model + grounding. 
- **Failures.** Retrieval Neo4j errors `503`; LLM `502`, no synthetic fallback; embedding `502`; graph expansion caught → `FAILED`, vector preserved; no evidence → explicit insufficient + no LLM fabrication; `retrieval` returned for no evidence; no hiding. 
- **Slow checks.** Ask retrieval + LLM actual ~45s+; no claim fixed model latency. Retrieval expansion huge serialization + duplicate query; duplicate query removed. Real LLM `qwen2.5:0.5b`. 

### Frontend redesign — Ask page

- Title `Ask Scientific Literature`; supporting copy exactly required.
- Large comfortable composer; placeholder; focus (`:focus-visible` + field); **Ask scientific question**; Enter submit; Shift+Enter newline; disabled + `aria-busy`; loading; duplicate `loading` guard; non-empty + 8000 + topK validation; suggestions; advanced collapsible `details`; topK + expand + decompose + centrality; no removed functionality.
- Answer section + insufficient + verified citations + source articles + metadata + scores + evidence + relationships + subquestions + retry + reset + responsive; readable whitespace + line clamps only on evidence not answer. 
- **Not** a cluttered row of permanent controls. No fake output. 

### Animation + transitions

- Single `motion-v`, no new dependency.
- Scroll `Reveal`, shorter .45s, no `blur`, no repeated layout animation; consistent `[.22,1,.36,1]`; stagger retained; route `page` opacity only .18s; buttons + cards short transforms; `prefers-reduced-motion`; no `ScientificGraphDemo` animation if reduced; no repeated teardown issue; canvas `resize` listener removed correctly; no obvious infinite CSS; `AnimatedCounter`. 
- **Real browser** navigation, route transitions, answer, graph, hover/tap paths via rendered output + event wiring; theme light/dark; responsive 390px `scrollWidth` no horizontal overflow; console clean. 
- **Cannot pixel-view** images in this model. No claim of subjective screenshot diff. 

### Application status

- `/health`, `/status`; actual `overall_status`, API, Neo4j, embedding, LLM; `connected/degraded/offline/checking`; independent `embedding_model_loaded`, Neo4j, Ollama `/api/tags`, model listed; **OpenAI `reachable` means credentials configured, not live completion** honestly labeled. No secrets/URI credentials returned; Neo4j URI shown local non-secret in existing field. Timeouts; optional service not total failure in frontend. Sensible 15s polling + initial checks; no fake ONLINE. 
- `graphStats` separate errors; status errors actionable. 

### Other pages

- **Landing** + Dashboard + Ask + Knowledge Graph + Pipeline + Evaluation + Dataset/Chunking + 404 all built. Real backend artifacts; `graphStats`, `chunks`, evaluation JSON; honest `—`, empty, error, loading; no hardcoded runtime stats. Existing original **PHASE-4 `n=0` honest limitation remains**, not converted to fake. `recentQueries` clearly session data. **No extra product features.** 
- Evaluation `BERTScore=—` if not calculated; aggregate only real JSON; no improvement percentages. 
- Dataset chunking counts real JSONL; projection artifact generated separately; no claim generated if absent; inspection. 
- Navigation + responsive + a11y labels + keyboard; no known dead controls. 

### Dependency + environment

- **Confirmed conflict:** `umap-learn==0.6.0` requires `numpy>=2`, incompatible with pinned `numpy==1.26.4` + scispacy `numpy<2`. **Changed only `umap-learn` to `==0.5.12`.** No model/dim/db change. Actual plot generated + current env tested; **full clean temp pip `--dry-run -r backend/requirements.txt` passed**; `pip` not run `--upgrade` indiscriminately. 
- Checked `requirements.txt`, no lockfile backend; verified generated `frontend/package-lock`, `npm ci --dry-run`, `npm run test/lint/typecheck/build`. 
- Pinned `@vue/test-utils==2.4.0` to retain Node 20 compatibility. Added `engines`. 
- `.python-version=3.12.3`, `Python 3.12`. 
- `.env.example` + `backend/.env.example` safe placeholders; added required local `.env` instructions; no overwrite real; `.env` ignored; no secrets committed. `graphrag-password` removed from examples/compose defaults; real local `.env` unchanged. 
- `.env.example` contains every used variable audited incl `VITE_API_TARGET`? This is frontend var; added separately in README; `VITE_API_TARGET` should not go backend `.env.example`. 
- No `pyproject.toml` needed. 

## Suspected / not confirmed findings

- Neo4j per-request pooling could be improved but no measured correctness issue; not rewritten. 
- Graph expansion response volume + retrieval latency measured; no undocumented pruning added due explicit no-cutoff requirement + output already bounded. 
- Prompt grounding reduces but cannot mathematically prevent a small LLM from making unsupported scientific prose; explicit citation sanitization tested, generation faithfulness remains model-dependent. 
- Neo4j title/pub_date absent in source; no values inferred. 
- `SEMANTIC_SIMILAR` in sample requires a connected chunk with actual qualifying relation; sample fallback honestly shows shared-entity if no SEMANTIC_SIMILAR for chosen chunk. 
- Screen-reader + responsive checks partial; no image/browser screenshot viewing. 
- **Phase-4 matching `n=0`, ~200 not processed** original documented limitation; machinery verified. Not called a code regression. 
- CPU-only hardware not tested; current hardware CUDA + CPU retry implemented. 
- OpenAI live completion not tested; no credentials; local real generation tested. 

## Reproduction record

1. `GET /api/v1/health`, `/api/v1/status`, `/api/v1/graph/stats`; `POST retrieval/query`, `POST generation/answer`.
2. Port 8000 returns 401 from Nidaan; port 8010 GraphRAG returns 200; `Authorization: Bearer invalid` GraphRAG 200; malformed GraphRAG 422; no `Authentication required` in GraphRAG.
3. Neo4j property inspection: original Chunk keys `chunk_id,text,embedding`, `article_id count=0`; after repair `article_id count=10635`; no data removed.
4. Graph output check: node types `Article,Chunk,Entity`, edge types `HAS_CHUNK,MENTIONS`, accurate source/target; `SEMANTIC_SIMILAR` query; live relationship count 2,779 (global); `SEMANTIC_SIMILAR` output only when sampled chunk has qualifying relation.
5. Ask real Puppeteer question → embedding → vector → expansion → rerank → real Ollama → answer + evidence; source IDs; no console errors; actual `SUCCESS`.
6. Chrome `/`, `/dashboard`, `/ask`, `/graph`, `/pipeline`, `/evaluation`, `/dataset`; mobile + dark; no console/network errors after favicon; horizontal overflow false. 
7. Graph canvas full pixels non-transparent; layout + render + fit + select event wiring. 

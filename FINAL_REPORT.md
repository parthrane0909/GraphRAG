# FINAL_REPORT — GraphRAG Science Complete Audit & Repair

**Date:** 2026-12-08  
**Project:** GraphRAG for Scientific Literature  
**Branch:** `main`  
**Result:** Confirmed defects repaired; full test + lint + typecheck + production build + real Neo4j + real Ollama + real browser checks run. Remaining honest limitations listed. **No test marked passed unless it ran.**

Detailed evidence: `docs/AUDIT_REPORT.md`, `docs/REPAIR_REPORT.md`, `docs/FINAL_REPORT.md`, `docs/DIRECTORY_INSPECTION.md`, `docs/ARCHITECTURE.md`, `docs/API.md`.

## 1. Original problems

1. **Ask page HTTP 401.** Full request lifecycle inspected.  
2. **Knowledge Graph blank.** Backend + Cytoscape + response + chunk discovery + lifecycle inspected.  
3. **Backend reliability.** FastAPI, config, Neo4j, driver, vector, embeddings, retrieval, graph, query decomposition, centrality, context, citations, LLM, Ollama, error/logging/timeouts/cleanup inspected.  
4. **Retrieval-to-generation.** Full on/off, decomposition, centrality, evidence, citation, scoring, failure checks.  
5. **UX + animation + status + all pages.** Ask redesign, Knowledge Graph redesign, responsive, reduced motion, real service checks, honest states.  
6. **Dependency/environment audit.** Conflicts + safe placeholders + setup.  

## 2. Confirmed root causes

### A. HTTP 401
- **Not caused by GraphRAG authentication.** No auth middleware/dependency; no Axios token/interceptor; no malformed `Authorization`.
- **Actual reproduction in this environment:** port 8000 is served by **Nidaan**, which returns HTTP 401 `{"detail":"Authentication required"}`. `GET` health/status/graph + `POST` retrieval/generation on that port return 401. Process working directory confirms `/home/parthrane/Parth/Internship/Nidaan/backend`.
- **Proxy:** GraphRAG Vite `/api` defaults to `localhost:8000`; on 8000 collision another app answers. Port 5173 may also belong to another project. GraphRAG has `VITE_API_TARGET`.
- **Clean GraphRAG verification:** backend 8010 + Vite 5185 target 8010; `VITE_API_TARGET`; valid `Authorization` does not block; invalid payload is 422 not 401; correct `/api/v1` + payload; **real retrieval + Ollama generation returns 200 + answer + evidence.**
- **No security disabled.** Conflicting service not modified or killed. User action in shared env: stop own conflicting service OR use free `8010/5185`, `VITE_API_TARGET`, `--strictPort`.

### B. Knowledge Graph
- No initial chunk; no real-ID discovery. Added real sample + `/graph/chunks` + auto-load + search + Explore.
- `related` shared-entity output mislabeled `SEMANTIC_SIMILAR`. Replaced accurate separate edges incl actual `SEMANTIC_SIMILAR`, `MENTIONS`, `HAS_CHUNK`.
- Lossy `WITH LIMIT`, response mismatch, no `SEMANTIC_SIMILAR`, no article title etc. Replaced accurate bounded query.
- No **`Chunk.article_id`** inserted. Confirmed actual keys `chunk_id,text,embedding`. Fixed + backfilled; retrieval uses `Chunk.article_id` or `Article-[:HAS_CHUNK]->Chunk`.
- Cytoscape created repeatedly without destroy; no render token; no measured layout; no resize; no fit; no edge. Fixed.
- Container `height`, responsive + inspector + zoom/pan/fit/reset + loading/error/empty. Favicon.
- No dangling emitted edge; bounded rendering; no fabricated science.

### C. Backend + retrieval reliability
- `_register_feature_routers` silently suppressed `ImportError`. Fixed.
- `MERGE_CHUNK`, source article IDs, title/date when available, Neo4j `coalesce`.
- `GRAPH_EXPANSION_DEPTH=2`, documented pattern, `SEMANTIC_SIMILAR` strict `>0.85`, vector 384 cosine, model MiniLM-L6-v2, graph schema + relationships unchanged.
- Retrieval query + response contract preserved; `article_title`, `article_pub_date` added; scores verified; alpha=.7 beta=.3; `G=1/(1+d)`; `S=alpha V + beta G`; expand on/off; failure `FAILED` + vector preserved; no evidence; no unsupported citation; `retrieval` result.
- **Citation repair:** `sanitize_citations` verifies against retrieved `article_id::chunk_id`; removes `[FAKE::nope]` / `[999]`; maps valid shorthand `[c1]` / `[1]`; `citations` only verified; source IDs actual. No claim to guarantee unsupported scientific prose absent; explicitly tested.
- Ollama actual model + URL + `/v1`; no streaming mismatch; timeout; response; error; provider abstraction + OpenAI; no hard-coded keys; CPU + accelerated fallback; model reuse + dims.
- Pydantic blank checks + existing `top_k`, max length; safe error; secrets sanitize; no rejected input echo. 

### D. Frontend + animation + UX + connectivity
- Ask redesigned, single retrieval, controls advanced + preserved, keyboard + validation + duplicate + loading + retry + empty + error + evidence + citations + source + responsive.
- Knowledge graph expanded.
- Motion restrained + reduced-motion + no blur + short transitions + correct listener cleanup + no repeated render.
- Status `checking/connected/degraded/offline`, API + Neo4j + embedding + LLM + Ollama + model, timeout + poll + no fake.
- All pages real + honest + no known dead buttons + responsive + a11y.
- No pixel-image viewing claimed. Real Chrome rendering + DOM + canvas pixels + console + mobile + dark. 

### E. Dependency conflict
- Original `umap-learn==0.6.0` conflicts `numpy==1.26.4`. Changed `umap-learn==0.5.12` only.
- Full clean temporary `pip install --dry-run -r backend/requirements.txt` **PASSED**.
- Real UMAP plots **PASSED**.
- `npm ci --dry-run`, test/lint/typecheck/build **PASSED**; Node20 test-utils pinned.
- No DB/model migration; no indiscriminate upgrade. 

## 3. Repairs implemented + files changed

See `docs/REPAIR_REPORT.md`. Backend `app/api`, `app/services`, `app/models`, `app/schemas`, `app/core`, `rag_pipeline`, requirements. Frontend `views`, `components`, `services`, `stores`, `styles`, `types`, `router` build, `package`, `vite`, `public`, tests. Infra `docker-compose`, env examples, `.gitignore`. Docs + FINAL_REPORT + AUDIT + REPAIR.

## 4. Backend test results — PASS

```text
76 passed in 84.46s
```
Includes unit + real-Neo4j integration + real matching PubMedQA + real BERTScore + E2E + real retrieval + real graph + query + evaluation + citation + error + status + embedding CPU + article + chunk + LLM + GDS tests.

**Ruff:** `All checks passed!`  
**mypy:** `Success: no issues found in 48 source files`  
Commands:
```bash
cd backend && source .venv/bin/activate
pytest -vv
ruff check app scripts rag_pipeline.py
mypy app rag_pipeline.py
```

## 5. Frontend test results — PASS

```text
Test Files  5 passed (5)
Tests       14 passed (14)
```
**ESLint:** pass  
**vue-tsc:** pass  
**Vite production + typecheck:** `✓ built in ...`  
Commands:
```bash
cd frontend
npm run test
npm run lint
npm run typecheck
npm run build
```
Tests cover rendering, nav shell, Ask + advanced + validation + duplicate + loading + answer + evidence + citation + error + retry + empty + suggestions + graph + evaluation + app. **Responsive + event wiring** checked with headless Chrome; test infrastructure not pixel-diff. 

## 6. Integration test results — PASS where infrastructure available

**Real Neo4j 5.26 + APOC + GDS** running `graphrag-neo4j`; `gds.version()` + `apoc.version()` verified (GDS 2.13.15; APOC 5.26.34 in verified session); actual counts:
```text
articles=5000
chunks=10635
entities=14736
HAS_CHUNK=10635
MENTIONS=39882
SEMANTIC_SIMILAR=2779
chunks_with_bad_or_missing_embedding=0
embedding_dimension=384
chunk_embedding_index ONLINE cosine
```
**Real Ollama `graphrag-ollama`:** `qwen2.5:0.5b` listed; `/v1/chat/completions`; direct test; full GraphRAG.  
**Real embeddings:** `sentence-transformers/all-MiniLM-L6-v2`, shape `(n,384)`, no invalid.  
**Real PubMedQA matching test** + real matching scenario; original **Phase-4 matching `n=0` limitation** honestly retained. 

**Real end-to-end:** Question → embedding → vector retrieval → graph expansion → reranking → real Ollama → answer + verified evidence + source IDs + chunks + citations path. `expand_graph` on/off; query decomposition; centrality independently tested. 

**Browser (headless Chrome + Puppeteer):** Landing, Dashboard, Ask, Knowledge Graph, Pipeline, Evaluation, Dataset; console/network; navigation; suggestion; query; answer; evidence; graph canvas + pixels; zoom/reset event wiring; inspector; mobile `390px`; dark/light; no horizontal overflow; no console errors. Favicon restored.  

**Not tested:** CPU-only hardware (current CUDA; CPU retry); OpenAI live (no key); production hosting; actual image screenshot diff; ~200 matching PubMedQA due original matching=0; paid infrastructure; browser tool unavailable but real Chrome tested. 

## 7. Neo4j verification + safety

No `docker compose down -v`, no volume removal, no `MATCH DETACH DELETE` reset, no DB recreate, no reingestion, no history rewriting. Additive `article_id` backfill only. No secrets printed or committed. Existing container/data preserved. 

## 8. Retrieval verification

Actual query `What is p53?`; actual `What is role of p53...`; real `article_id`, `chunk_id`, text, `V/G/S`, `d`, expansion; source; `article_title` + `pub_date` when source has them; `Evidence` + `Inference` prompt. **Retrieval count** `initial_vector_results`, `graph_expanded_results`, `final_ranked_chunks`. **Bounded actual output** + visualization.  

**Important honest performance/completeness finding:** no entity-degree cutoff is introduced; depth-2 shared-entity expansion can yield thousands of real `graph_expanded_results`. `final` + LLM evidence bounded. LLM + retrieval actual ~45s+ with small model; not claimed fixed. 

## 9. Citation verification

Supported `[A1::c1]`, real `[article_id::chunk_id]`; verified `[chunk_id]`, `[1]` mapped; hallucinated `[FAKE::nope]`, `[999]`, unsupported `article::chunk` removed; citation list filtered to actual retrieved; source IDs actual; insufficient when no evidence; errors not converted to fabricated answer. 

## 10. Ask page UX improvements

Clean hierarchy; question focus; simple + advanced; suggestions; answer/evidence separation; scientific formatting; honest insufficient + error + empty + loading; keyboard + disabled + retry + reset + responsive; title + supporting copy as requested. 

## 11. Animation + performance improvements

Single animation library; no extra; short opacity/transform; route + reveal + stagger + hover + graph; reduced motion; no blur; no repeated graph; no forced rendering; no known leaks; production build; real responsiveness + theme. No unmeasured claim. 

## 12. Known limitations

- **Phase-4 original matching `n=0`, ~200 not processed** on documented `scientific_papers` + random-5000 because source has no PubMed ID; matching recovery + machinery + real matching test verified; actual count + limitation; no expansion; no invented eval. 
- `alexaapo/scientific_papers` not resolvable; `armanc` recorded mirror; no source title/pub_date/PMID; null. 
- Article-level gold approximation; not manual chunk annotation. 
- `scientific_papers` source + QA real data; no invented scientific answers/citations. 
- Small local `qwen2.5:0.5b`; prose faithfulness model-dependent; no clinical claims. 
- Neo4j required; per-request pooling; no production auth added because local app no auth; port conflict external. 
- CPU-only hardware not tested; actual current accelerated + CPU retry. 
- No browser pixel screenshot viewing; no image-input; headless tests only. 
- `SEMANTIC_SIMILAR` sample may show shared-entity if selected chunk has no qualifying relation; actual global count. 
- `OpenAI reachable` means key configured not live; `Local LLM reachable` means server inventory, model flag separate. 
- No secrets in repo; `.env` not committed. Historical Git contains only placeholders, no history rewrite. 

## 13. Remaining unresolved issues

Only external / out-of-scope items above. **No confirmed test, lint, typecheck, production build, core integration, retrieval, generation, citation, Knowledge Graph, or UX check is left failing.** **No known dead interactive controls.** 

**External blockers in this shared environment:** port 8000 + 5173 currently used by Nidaan, not GraphRAG; verified GraphRAG on alternate ports; not stopped Nidaan. User can start on alternate ports immediately. 

## 14. Final acceptance checklist

Legend **PASS** verified; **PARTIAL** honest; **NOT TESTED**; **FAIL** confirmed unresolved.

### Backend
- FastAPI starts — PASS  
- health/status — PASS  
- Neo4j — PASS  
- graph stats — PASS  
- embeddings — PASS  
- retrieval actual scientific chunks — PASS  
- graph expansion actual relationships — PASS  
- Ollama — PASS  
- real LLM — PASS  
- citations actual + no explicit unsupported — PASS  
- no unexplained GraphRAG 401/502 — PASS; **environmental 401 on port 8000 explained + reproducible; not GraphRAG**  
- Neo4j failure / LLM failure / invalid payload / retry — PASS  

### Knowledge Graph
- auto initial real sample — PASS  
- real nodes/edges — PASS  
- chunk search + explore — PASS  
- node + relationship — PASS  
- zoom/pan/fit/reset — PASS wiring + Chrome  
- empty/error + loading — PASS  
- responsive + correct type + no dangling + no false SEMANTIC_SIMILAR — PASS  

### Ask
- composer + submit + advanced + suggestions + answer + sources + citations + retrieval + metadata + graph + scores — PASS  
- loading/error/empty/retry/validation/duplicate/keyboard/responsive + ask another — PASS  

### UX
- smooth route + no glitch + reduced motion + hierarchy + restrained + console + theme + responsive + dark — PASS  
- pixel screenshot diff — NOT TESTED (no image viewing/browser screenshot diff tool); honest  

### Quality
- backend/frontend tests — PASS  
- lint + typecheck + build — PASS  
- integration + E2E where infra — PASS  
- docs + `.env.example` + safe placeholders + no secrets + no data loss + Git diff — PASS  

### Phase-4 honesty
- Machinery + real matching verified; actual matching `n=0`; ~200 target **PARTIAL**, no fabrication.  

## 15. Exact commands

```bash
# infrastructure (do NOT run down -v unless you intend to destroy data)
cd GraphRAG
cp .env.example .env
cp backend/.env.example backend/.env
# set matching NEO4J_PASSWORD in both; LLM_PROVIDER=local
docker compose up -d neo4j
docker compose --profile llm up -d
docker compose exec ollama ollama pull qwen2.5:0.5b

# backend
python3.12 -m venv backend/.venv
source backend/.venv/bin/activate          # backend shell
pip install -r backend/requirements.txt
bash backend/scripts/install_models.sh
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# tests
pytest -vv
ruff check app scripts rag_pipeline.py
mypy app rag_pipeline.py

# frontend (new terminal)
cd ../frontend
npm install
npm run dev
npm run test
npm run lint
npm run typecheck
npm run build

# evaluation
cd ../backend
python scripts/prepare_dataset.py
python scripts/chunker.py --strategy all
python scripts/build_graph.py --chunks-name semantic
python scripts/evaluate.py
```

Free-port version is documented in `README.md`. 

# PLAN — GraphRAG for Scientific Literature

> Companion to `REQUIREMENTS.md`. Created in Increment 0 before implementation. Updated after
> every increment. **Implementation does not begin until REQUIREMENTS.md + PLAN.md are consistent.**

## 1. Initial directory inspection findings

Full details in `docs/DIRECTORY_INSPECTION.md`. Summary:

- **Clean slate**: no code, no manifests, no docs, no env, no Git. Only 9 PNG screenshots.
- **No Git repo** → will `git init` after docs; preserve nothing existing; no user changes at risk.
- **Screenshots = reference template**, not app assets. Reference = "Vision by Eloqwnt" sales site
  (Dribbble 27838632 + `vision-ten-alpha.vercel.app`); **must not** copy sales content.
- **Model has no image input** + **no browser tool** in this environment. Screenshots inspected
  **programmatically** (OCR + boxes + color histograms); live reference CSS tokens extracted;
  visual fidelity verified via extracted tokens + automated tests, **not** pixel diffing.
- **Env**: Python 3.12.3, Node 20, npm 10, Docker daemon up, network to PyPI/HF/GitHub/DockerHub,
  **no LLM API key** → local **Ollama `qwen2.5:0.5b`** default + OpenAI-compatible provider.
- **Neo4j 5.26-community + APOC + GDS** verified starting; **scispacy `en_core_sci_sm` +
  `en_ner_bionlp13cg_md`** verified; `en_core_web_sm` fallback; **all-MiniLM-L6-v2** next.

## 2. Architecture plan

**Style:** modular monolith. No microservices. Two apps + one infra compose.

```
GraphRAG/
├── REQUIREMENTS.md  PLAN.md  README.md  .env.example  .gitignore
├── docker-compose.yml                      # Neo4j(+APOC+GDS) [+ ollama profile]
├── docs/  DIRECTORY_INSPECTION.md  ARCHITECTURE.md  API.md
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/routes/  health.py status.py ingestion.py chunking.py graph.py
│   │   │                retrieval.py generation.py evaluation.py
│   │   ├── core/        config.py logging.py exceptions.py
│   │   ├── models/      article.py chunk.py entity.py retrieval.py generation.py
│   │   ├── services/    dataset_service.py preprocessing_service.py embedding_service.py
│   │   │                entity_extraction_service.py chunking_service.py graph_service.py
│   │   │                vector_service.py retrieval_service.py reranking_service.py
│   │   │                llm_service.py query_decomposition_service.py evaluation_service.py
│   │   ├── providers/llm/  base.py openai_provider.py local_provider.py
│   │   ├── repositories/   neo4j_repository.py
│   │   └── schemas/        requests.py responses.py
│   ├── rag_pipeline.py                     # DELIVERABLE: retrieve + generate facade
│   ├── scripts/  download_dataset.py prepare_dataset.py chunker.py build_graph.py evaluate.py
│   ├── tests/  unit/ integration/ e2e/
│   ├── notebooks/ evaluation_report.md
│   ├── data/  raw/ processed/ chunks/ evaluation/
│   └── requirements.txt  .env.example
├── frontend/
│   ├── src/ assets/ components/{common,layout,graph,retrieval,visualization,ui}
│   │        views/{LandingView,DashboardView,QueryView,KnowledgeGraphView,PipelineView,
│   │               EvaluationView,DatasetView}.vue
│   │        layouts/ router/ stores/ services/ composables/ types/ animations/ styles/
│   │        App.vue main.ts
│   ├── public/ package.json vite.config.ts tailwind.config.ts
```

**Backend layering:** routes → services → repositories → Neo4j; providers isolate LLM;
pure functions (chunking/scoring/metrics) unit-tested without infra; external services mocked.
**Frontend:** feature components + Pinia stores + `services/api.ts` (Axios); Cytoscape graph
wrapper; motion composables; typed API contracts mirroring backend.

## 3. Technology decisions (pinned, verified)

Backend Python 3.12; FastAPI; Pydantic v2; Neo4j driver; sentence-transformers +
**all-MiniLM-L6-v2** (384); scispacy `en_core_sci_sm`+`en_ner_bionlp13cg_md` (spaCy fallback);
HF datasets `alexaapo/scientific_papers[pubmed]` + `pubmed_qa[pqa_labeled]`; HDBSCAN + sklearn
agglomerative; rouge_score; bert_score; UMAP/t-SNE; pytest; ruff; mypy.
LLM: `OpenAIProvider` + `LocalProvider` (OpenAI-compatible Ollama/TGI); env config.
Frontend Vue 3 + TS + Vite + Tailwind + Pinia + Vue Router + Axios + **Motion** + **Cytoscape.js**.
Infra: **Neo4j 5.26-community + APOC + GDS**; Ollama optional; compose; no other DB/broker.

## 4. Implementation phases (mapped to spec Increments 0–13)

- **Inc 0** inspection + REQUIREMENTS + PLAN + architecture ✔ (this step)
- **Inc 1** backend foundation: venv, FastAPI, settings, logging, exceptions, `/health`, tests
- **Inc 2** dataset pipeline (download/prepare/audit/PubMedQA filter/config)
- **Inc 3** semantic chunking: 3 strategies, JSONL, projection viz, tests — `chunker.py`
- **Inc 4** embeddings + entity extraction + normalization + tests
- **Inc 5** Neo4j: config, schema, constraints, nodes, rels, `SEMANTIC_SIMILAR>0.85`, vector idx,
  batched `UNWIND`, retry, `MERGE`, validation
- **Inc 6** retrieval `retrieve(query,top_k=5,expand_graph=True)`, depth-2, dedup, `S=αV+βG`,
  contract, failure handling, tests
- **Inc 7** LLM provider abstraction + OpenAI + local + grounded prompt + errors + tests;
  `rag_pipeline.py`
- **Inc 8** Phase-3 10-question on/off comparison artifact
- **Inc 9** evaluation: gold map, Recall@5/10, MRR, ROUGE-L, BERTScore, ~200, report, optional
  fixed baseline — `evaluate.py`
- **Inc 10** optimization: query decomposition; GDS projection; PageRank + Betweenness; `S_final`;
  tests
- **Inc 11** frontend foundation: Vite, design tokens from reference, typography, layout, nav,
  motion, reusable components, responsive
- **Inc 12** frontend features: Landing/overview, Dashboard, Ask, Graph Explorer, Pipeline,
  Evaluation, Dataset/Chunking; API integration; states
- **Inc 13** visual refinement vs reference tokens; motion; perf; responsive; a11y
- **Inc 14** integration + verification: backend tests, frontend tests, e2e, build, lint,
  typecheck, secrets audit, README/docs, Git milestones, final report

## 5. Task breakdown per increment

Each increment: implement → run relevant tests → fix regressions → update PLAN → update docs →
verify acceptance. Commands standardized in README.

- **Backend foundation**: `core/config.py` pydantic-settings; `core/logging.py`; `core/exceptions`
  + handlers; `main.py` CORS + proxy; `routes/health`; tests.
- **Dataset**: `dataset_service` (`load_scientific_papers`, sample seed=42, id/metadata
  normalization, `load_pubmed_qa`, filter, audit, save config+audit); scripts; tests w/ fixtures.
- **Chunking**: tokenizer (`AutoTokenizer` all-MiniLM); `chunker.py` + `chunking_service`;
  strategies; JSONL; provenance; projection; tests incl. noise/no-drop.
- **Embedding/Entity**: `embedding_service` (batch, cache, dim=384, retry); `entity_extraction_
  service` (scispacy→spacy fallback; `normalize_entity`); tests.
- **Graph**: `neo4j_repository` (driver, retry, `UNWIND` batches, `MERGE`, constraints, vector
  index DDL, cypher); `graph_service`; `vector_service`; similarity; validation; tests + optional
  integration vs live Neo4j.
- **Retrieval**: `retrieval_service.retrieve`; depth-2 Cypher; dedup; `reranking_service` fusion;
  contract models; failure mode; tests.
- **LLM**: `providers.llm.base`; `openai_provider`; `local_provider`; `llm_service`; prompt
  template; grounding; `rag_pipeline.py`; tests w/ mocked provider.
- **Eval**: `evaluation_service`; gold map; metrics fns (tested); BERTScore; orchestrate top-10;
  ~200; report; baseline; `evaluate.py`.
- **Opt**: `query_decomposition_service`; GDS projection; PageRank/Betweenness; normalize;
  `S_final`; tests.
- **Frontend**: scaffold; design system (tokens from reference); components; views; api; stores;
  motion; graph; responsive; tests.
- **Docs**: README full; ARCHITECTURE; API; env examples; compose; eval report; honesty.

## 6. Dependencies

- **Backend**: Python 3.12 + pinned `requirements.txt`. scispacy models separate install
  (documented); `all-MiniLM-L6-v2` HF download; `bert_score` model download. No key needed for
  local provider. 
- **Frontend**: Node 20 + pinned `package.json`. 
- **Infra**: Docker; Neo4j 5.26 + APOC + GDS; optional Ollama. 
- **Order**: Inc1→2→3→4→5→6→7→9→10→11→12→13→14; Inc8 after 7. No later increment starts on a
  broken earlier one.

## 7. Milestones (Git, major only)

1. `feat: establish project foundation and architecture`
2. `feat: implement dataset pipeline and semantic chunking`
3. `feat: build Neo4j knowledge graph`
4. `feat: implement graph-enhanced retrieval and grounded generation`
5. `feat: implement evaluation pipeline`
6. `feat: add query decomposition and graph reranking`
7. `feat: implement frontend foundation and design system`
8. `feat: implement interactive GraphRAG frontend`
9. `test: complete integration and end-to-end verification`
10. `docs: finalize project documentation`

Commit only at milestones; inspect `git diff`; stage only relevant; never stage secrets; no
reset --hard / clean -fd / force-push / history rewrite / branch delete.

## 8. Testing strategy

- **Unit** (no infra, no keys): pure logic (chunking, fusion, metrics, normalization, validation,
  decomposition parsing, provider w/ mocked HTTP); seeded reproducibility.
- **Integration**: real **Neo4j** (this env) — schema, constraints, vector index, batch, retrieval,
  GDS; **real local LLM** smoke (Ollama) where available; skipped≠passed.
- **Frontend**: Vitest + @vue/test-utils; render/nav/submit/loading/answer/evidence/graph/empty/
  error/metrics; headless render smoke + build.
- **E2E**: full Question→…→Evidence chain (backend integration test + frontend test).
- **Distinguish** Passed/Failed/Skipped/Not-executed in reports.

## 9. Acceptance criteria `[DOC]` (full checklist in final report)

Per `REQUIREMENTS.md` §19 + spec §24: DATA / CHUNKING / KNOWLEDGE GRAPH / RETRIEVAL / GENERATION
/ EVALUATION / OPTIMIZATION / FRONTEND / QUALITY. **PASS only with evidence.** Nothing fabricated.

**Phase gates:** don't proceed if earlier increment broken. **Final gates:** backend tests,
frontend tests, e2e where infra, production build, lint, typecheck, secrets audit, docs, git.

## 10. Risks `[DOC]`

| Risk | Mitigation |
|------|-----------|
| scientific_papers/pubmed_qa schema drift | tolerant field mapping; audit; fixtures; fail loudly |
| ~200 matching QA may be fewer | report actual; document limitation; no expansion |
| scispacy model/version | verified install; spacy fallback; sentencizer+regex fallback |
| GDS↔Neo4j version mismatch | pinned 5.26 + compatible GDS; verify `RETURN gds.version()`; honest report |
| Embedding cost/time @5k | batch; cache; reuse; CPU ok |
| BERTScore model download | one-time; cache; document |
| **No LLM key** | local Ollama default; provider abstraction; unit tests mock provider; clear errors |
| **No image input** | programmatic screenshot analysis + extracted reference tokens; document limit |
| **No browser tool** | headless render smoke + DOM tests + build; document; no false screenshot-QA claims |
| Small local LLM quality | treat decomposition/eval honestly; no fabricated numbers; report actual scores |
| Gold article-level recall ceiling | document approximation; optional manual chunk annotation later |
| Neo4j not running in some env | clear error; compose; tests skip integration (reported, not passed) |

## 11. Open questions `[OPEN]` (non-blocking; safe assumptions chosen)

Production Neo4j Enterprise vs community; hosted vs local LLM in production; final tuned
`alpha/beta/lambda` (needs real eval); exact eval count actual; chunk-level gold manual annotation;
CI provider; license. Proceeding per stop-condition rule; no stakeholder available.

## 12. Assumptions `[ASSUME]`

See `REQUIREMENTS.md` §20 + final report. Key: chunk-id scheme; distance/`G` semantics; V
normalization; `alpha=0.7,beta=0.3,lambda=0.7`; sentence-chunk 256; model tokenizer; typed
scispacy NER + conservative normalization; Ollama `qwen2.5:0.5b`; OpenAI-compatible local; in-
process jobs; Cytoscape; Motion; article-level gold; noise→singleton; `seed=42`.

## 13. Git milestone strategy

Inspect `git status` + `git branch --show-current` + `git log -5 --oneline`; `git init` (clean
slate, no interference); `.gitignore` (`.env`, `.venv`, `node_modules`, `__pycache__`, data
artifacts policy, `dist`, logs); commit milestones in §7; review `git diff`; **no** destructive
ops; **no** secrets; honest uncommitted reporting.

## 14. Execution log (updated per increment)

- **Inc 0** ✔ inspection + REQUIREMENTS.md + PLAN.md + docs/DIRECTORY_INSPECTION.md.
- Env verified: Neo4j 5.26+APOC+GDS up; Ollama `qwen2.5:0.5b`; scispacy; venv.
- **Inc 1** ✔ backend foundation: FastAPI, pydantic-settings, sanitized logging, exceptions,
  /health + /status, pinned requirements, **4 tests**.
- **Inc 2** ✔ dataset: scientific_papers[pubmed] + PubMedQA[pqa_labeled], reproducible 5000 seed=42,
  matching filter, audit, **real run: 5000 / total 119924 / mirror armanc / matching 0 honest**, tests.
  *Finding:* `alexaapo/scientific_papers` not on Hub → `armanc` mirror; no PMID/title/date; PMID recovery.
- **Inc 3** ✔ chunking: fixed 100/0 + sentence(256) + semantic(HDBSCAN+agglomerative, noise kept,
  order), JSONL, **real 15466/7687/10635**, UMAP plots, `chunker.py`, tests.
- **Inc 4** ✔ embeddings (MiniLM-L6-v2,384,batch,cache,validate) + scispacy typed NER + conservative
  norm + fallback, tests. **Inc 5** ✔ Neo4j 5.26+APOC+GDS, schema+constraints, UNWIND, retry, MERGE,
  **SEMANTIC_SIMILAR strictly >0.85**, **vector idx ONLINE 384 cosine**, **real 5000/10635/14736/
  39882/2779**, validate, tests. **Inc 6** ✔ retrieval `retrieve(query,top_k=5,expand_graph=True)`,
  **depth-2**, cycle+dup, dedup, **S=αV+βG α.7 β.3 G=1/(1+d)**, contract, **FAILED→vector preserved**,
  tests. **Inc 7** ✔ LLM base+OpenAI+local(Ollama/TGI), no hard-coded creds, grounded prompt,
  citations, insufficient, error, `rag_pipeline.py`, tests. **Real Ollama e2e passed.**
- **Inc 8** ✔ Phase-3 **10-question** off/on comparison real artifact.
- **Inc 9** ✔ evaluation: gold schema, **article-level gold stated**, top-10, **Recall@5/Recall@10/
  MRR/ROUGE-L/BERTScore** (tested incl real BERTScore), config+model+dataset+aggregation+
  per-question+aggregate, **optional fixed baseline**, report, `evaluate.py`. **Real matching
  scenario (real PubMedQA+Neo4j) passed; strict matching honestly n=0** (source limitation documented).
- **Inc 10** ✔ query decomposition (lightweight LLM, original kept, merge+dedup, simple not forced,
  fallback) + **GDS projection + PageRank + Betweenness + normalized C + S_final=λS+(1−λ)C λ=.7**,
  tests. **GDS 2.13 verified real.**
- **Inc 11–13** ✔ **Vue 3+TS+Vite+Tailwind+Pinia+Router+Axios**, design tokens from reference
  (Aspekta extracted + DM Mono, palette, 28px, dark/light, reduced-motion), **motion-v** scroll
  reveals + stagger + counters + transitions, **Cytoscape** graph (pan/zoom/select/hover/highlight/
  expand/fit), views Landing/Dashboard/Ask/Graph/Pipeline/Evaluation/Dataset/404, honest states,
  responsive, a11y; **production build + 11 frontend tests + lint + typecheck green.**
- **Inc 14** ✔ API routes + schemas + validation + error envelope; **Docker compose Neo4j+APOC+GDS
  (+Ollama profile)**; **70 backend + 11 frontend tests**; **ruff + mypy + eslint + vue-tsc +
  build green**; **real headless Chrome render + Vite proxy**; **secrets audit**; **README +
  REQUIREMENTS + PLAN + ARCHITECTURE + API + inspection + eval report + .env.example**; git
  milestones. **evaluation artifact generated.**
- *Update tracking continues in final report.*

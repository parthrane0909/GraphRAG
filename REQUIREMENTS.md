# REQUIREMENTS — GraphRAG for Scientific Literature

> **Source of truth.** This document preserves every requirement from the project specification,
> marks recommended fills explicitly, and assigns stable IDs. Nothing here may be silently changed.
> Created **before** any implementation code (Increment 0).

## Legend

- **[DOC]** Documented requirement — explicitly specified in the task; immutable.
- **[FILL]** Recommended fill — sensible default chosen where detail is missing; safe to revisit with approval.
- **[ASSUME]** Assumption — reasonable engineering decision; documented, not a new business requirement.
- **[OPEN]** Open question — needs stakeholder decision (see §Open Questions).

---

## 1. Project objective

Build a Graph-based Retrieval-Augmented Generation (**GraphRAG**) system answering complex
questions over scientific literature using **PubMed abstracts**, combining semantic chunking,
sentence embeddings, scientific entity extraction, a Neo4j knowledge graph, vector similarity
search, graph traversal + expansion, retrieval fusion + reranking, LLM answer generation, query
decomposition for multi-hop questions, graph-centrality reranking, quantitative evaluation, and
interactive visualization. **Primary focus is architecture demonstrating that semantic chunking +
knowledge graphs + graph-enhanced retrieval improve evidence discovery and answer generation —
not merely a chatbot.** [DOC]

## 2. Project context

- Five sequential phases [DOC]: **Phase 1** Semantic Chunking; **Phase 2** Neo4j Knowledge Graph;
  **Phase 3** Graph-Enhanced Retrieval + Generation; **Phase 4** Full Evaluation;
  **Phase 5** Optimization + Interactive Demo.
- Professional GitHub portfolio project: modular, maintainable, reproducible, testable [DOC].
- Visual direction: reproduce premium SaaS motion + interactive storytelling **language** of the
  reference (Dribbble shot 27838632 / `vision-ten-alpha.vercel.app`, designer Eloqwnt); supplied
  local screenshots are primary visual reference; **not** its sales content [DOC].

## 3. Scope

**In scope:** dataset pipeline; 3 chunking strategies; embeddings; entity extraction; Neo4j graph;
vector index; retrieval + fusion + reranking; LLM provider abstraction + grounded generation;
query decomposition; GDS centrality reranking; evaluation (recall/MRR/ROUGE-L/BERTScore) +
optional fixed baseline; 10-question manual comparison; Vue 3 interactive demo; REST API; tests;
docs; Docker infra.

**Out-of-scope (explicitly not added):** sales pages, pricing, CRM, chatbot-only UX, unrelated
features, unnecessary microservices/databases/brokers/frameworks; **no fake data**; no PostgreSQL/
MongoDB/Redis unless a documented need arises (it does not) [DOC].

## 4. Non-functional requirements

| ID | Requirement |
|----|-------------|
| NFR-SEC-001 | No hard-coded API keys/passwords/DB credentials/URLs; env vars; `.env` git-ignored; `.env.example` [DOC] |
| NFR-SEC-002 | Sanitized logs; no secrets in frontend; input validation [DOC] |
| NFR-REL-001 | Handle Neo4j failure, LLM failure, missing dataset records, embedding failure, empty retrieval; meaningful errors [DOC] |
| NFR-REL-002 | Transaction-safe graph ingestion; retry transient failures; idempotent `MERGE`; uniqueness constraints [DOC] |
| NFR-PERF-001 | Batch processing; no recompute of embeddings; model reuse; efficient graph queries; no unnecessary re-render; optimize large subgraphs [DOC] |
| NFR-MAINT-001 | Modular services; typed interfaces; clear config; meaningful logging; consistent naming; docs; automated tests [DOC] |
| NFR-REPRO-001 | Fixed random seed; recorded model + dataset versions; saved experiment configs; reproducible eval scripts [DOC] |
| NFR-UX-001 | Loading states; error states; empty-result states; responsive; accessible [DOC] |
| NFR-MOTION-001 | Smooth entrance + scroll reveal + stagger; natural easing; no jank; `prefers-reduced-motion`; no excess; no continuous rendering [DOC] |

## 5. Technology stack

**Backend** [DOC recommended]: Python **3.12**, **FastAPI**, **Pydantic v2**, SQLAlchemy only if a
relational layer is truly needed (it is not), **Neo4j Python Driver**, **Sentence-Transformers**,
**all-MiniLM-L6-v2**, **SciSpacy** (`en_core_sci_sm` + typed `en_ner_bionlp13cg_md`, fallback
spaCy `en_core_web_sm`) [ASSUME typed NER variant; spec allows SciSpacy **or** spaCy], spaCy,
**Hugging Face Datasets**, **HDBSCAN** (default) + **agglomerative** alternative, scikit-learn,
NumPy, Pandas, **rouge_score**, **bert_score**, matplotlib, Plotly, **UMAP or t-SNE**, pyvis or
networkx. Pinned, mutually compatible versions in `requirements.txt`.

**Graph DB** [DOC]: **Neo4j** + **APOC** + **Neo4j GDS** + **Neo4j vector index**. Neo4j 5.26
community + plugins [ASSUME version, verified compatible]. Primary database; no other infra.

**LLM** [DOC]: provider abstraction; **OpenAI API OR local TGI/Ollama**; no hard-coded credentials.
[ASSUME] `LocalProvider` targets any **OpenAI-compatible** local server; `OpenAIProvider` uses
`OPENAI_API_KEY`. Local-first default **Ollama** + `qwen2.5:0.5b` [FILL] for a credential-free demo.
"lightweight LLM" for query decomposition = same provider [FILL].

**Frontend** [DOC recommended]: **Vue 3 + TypeScript + Vite + Tailwind CSS + Pinia + Vue Router +
Axios + suitable animation lib + suitable graph lib**. Animation: **Motion for Vue / @vueuse/motion**
vs GSAP — choose **one**: **Motion** (`motion-v`, successor to Framer Motion) [ASSUME]; no double
install. Graph: **Cytoscape.js** (`cytoscape` + `cytoscape-dagre`, pan/zoom/select/hover/highlight/
expand; canvas; good perf) chosen over D3 after evaluation [ASSUME]; `@vueuse/core`. npm.

**Package management** [DOC]: backend venv + `pip` + `backend/requirements.txt`; frontend npm.
**Docker** [DOC]: Docker Compose for Neo4j + optional Ollama; Neo4j APOC + GDS configured.

---

## 6. Data requirements  `[DOC]`

| ID | Requirement |
|----|-------------|
| FR-DATA-001 | Scientific abstracts: HF **`alexaapo/scientific_papers`**, subset **`pubmed`**, loaded via Hugging Face Datasets |
| FR-DATA-002 | Sample exactly **5,000 abstracts**; reproducible **fixed random seed** |
| FR-DATA-003 | **Stable article identifiers** preserved; never fabricated |
| FR-DATA-004 | Preserve available article metadata; extract **title** + **publication date** where available; **no fabricated metadata** |
| FR-DATA-005 | Handle missing metadata safely |
| FR-DATA-006 | QA: **`pubmed_qa`** subset **`pqa_labeled`**; retain only questions whose **PubMed ID** is in the selected 5,000 |
| FR-DATA-007 | Record dataset statistics; save dataset processing config |
| FR-DATA-008 | **Dataset audit**: total source records, selected abstract count, matching QA record count, missing article identifiers, missing metadata, usable evaluation records |
| FR-DATA-009 | Do not silently expand dataset if fewer matching QA records; Phase-4 target ~200 matching; report actual count + document limitation |
| FR-DATA-010 | Dataset version + processing config recorded (reproducibility) |

**Dataset processing config saved** [FILL]: `data/processed/dataset_config.json` (dataset names,
subsets, seed, sample size, version info, filters). **Audit artifact** [FILL]:
`data/processed/dataset_audit.json` + Markdown rendering.

---

## 7. Phase 1 — Semantic chunking  `[DOC]`

### Three distinct strategies

| ID | Requirement |
|----|-------------|
| FR-CHUNK-001 | **Strategy 1 FIXED-TOKEN BASELINE**: exactly **100 tokens**, **no overlap** [DOC] |
| FR-CHUNK-002 | **Strategy 2 SENTENCE-BOUNDARY**: split abstracts into sentences; merge until token limit; **consistent tokenizer**; intact boundaries; configurable sentence-chunk token limit; **preserve final incomplete chunk**; **preserve order** [DOC]; limit **not** 100 by default [FILL sentence_chunk_token_limit, default 256] |
| FR-CHUNK-003 | **Strategy 3 SEMANTIC CLUSTERING**: embed **every sentence** with **all-MiniLM-L6-v2**; **HDBSCAN** (recommended default) **or agglomerative**; each cluster → chunk; **preserve sentence indices**; **preserve article association**; **restore original sentence order inside cluster**; **noise points not silently discarded**; store clustering params; agglomerative alternative kept; params configurable [DOC] |
| FR-CHUNK-004 | Embedding model `sentence-transformers/all-MiniLM-L6-v2`, **dim 384** [DOC] |
| FR-CHUNK-005 | **Noise handling** [FILL]: HDBSCAN `-1` noise sentences are retained — emitted as singleton chunks (or merged with nearest cluster per config), never dropped; logged |

### Chunk output `[DOC]`

- Strategy-specific **JSONL** files. Each line contains at least:
```json
{ "article_id": "...", "chunk_id": "...", "text": "...", "strategy": "..." }
```
- Additional internal provenance may be stored separately [DOC].
- Outputs: `data/chunks/fixed_token.jsonl`, `data/chunks/sentence.jsonl`, `data/chunks/semantic.jsonl`
  [FILL]; per-strategy counts recorded.
- `chunk_id` stable + unique; scheme `"{article_id}::{strategy}::{seq}"` [FILL, ASSUME].

### Visualization `[DOC]`

- **t-SNE or UMAP**; sentence-embedding visualization; cluster-coloring; strategy comparison where
  useful; validation plot. Artifact `data/chunks/embedding_projection.png` (+ `.html` Plotly if
  used) [FILL]. Real data only.

### Deliverables `[DOC]`

- `chunker.py`, chunk files per strategy, validation plot, relevant tests. [provided at
  `backend/scripts/chunker.py` + service; CLI]

---

## 8. Phase 2 — Neo4j knowledge graph  `[DOC]`

### Graph schema `[DOC]`

```
(:Article { article_id, title, pub_date })
(:Chunk   { chunk_id, text, embedding })      embedding LIST<FLOAT>, dim 384
(:Entity  { name, type })

(:Article)-[:HAS_CHUNK]->(:Chunk)
(:Chunk)-[:MENTIONS]->(:Entity)
(:Chunk)-[:SEMANTIC_SIMILAR]->(:Chunk)
```

| ID | Requirement |
|----|-------------|
| FR-GRAPH-001 | Node/relationship types exactly as above; properties exactly as above |
| FR-GRAPH-002 | `embedding` `LIST<FLOAT>`, **dim 384**, validated |
| FR-GRAPH-003 | **`SEMANTIC_SIMILAR`**: cosine similarity **strictly `> 0.85`**; threshold preserved exactly; no other threshold |
| FR-GRAPH-004 | **Vector index** on `Chunk.embedding`, **384 dims**, **cosine**; correct syntax for selected Neo4j version (5.26 verified); validated operational |
| FR-GRAPH-005 | DB config; **Neo4j Python Driver** connection; env-based credentials; no hard-coded secrets |
| FR-GRAPH-006 | Generate embeddings; **SciSpacy or spaCy** entity extraction; **conservative entity-name normalization** |
| FR-GRAPH-007 | Create Article / Chunk / Entity; `HAS_CHUNK`; `MENTIONS`; `SEMANTIC_SIMILAR` |
| FR-GRAPH-008 | Calculate semantic similarities; create qualifying pairs |
| FR-GRAPH-009 | **No entity-degree cutoff** introduced |
| FR-GRAPH-010 | Validate DB contents (counts, embeddings, index, relationships) |

### Ingestion `[DOC]`

- **Cypher `UNWIND`**; **batch insertion**; **transactions**; **configurable batch sizes**;
  **retry** transient failures; **stable identifiers**; **idempotent `MERGE`**; **uniqueness
  constraints**; **no duplicate nodes/relationships**. 

Constraints [FILL]: `Article.article_id UNIQUE`, `Chunk.chunk_id UNIQUE`, `(Entity.name,Entity.type)`
unique composite. Target ~5,000 chunks / ~10,000 entities approximate (not forced) [DOC].

**Semantic-similarity computation** [FILL]: blocked pairwise cosine over 384-d vectors; only
pairs `sim > 0.85` emitted; symmetric duplicates avoided; idempotent `MERGE`. 

**APOC/GDS** [DOC]: configured in Docker; APOC used for helpers where appropriate; GDS for Phase 5.

---

## 9. Phase 3 — GraphRAG retrieval + generation  `[DOC]`

### Retrieval contract

```
retrieve(query, top_k=5, expand_graph=True)
```

| ID | Requirement |
|----|-------------|
| FR-RAG-001 | Exact signature; **default `top_k=5`** [DOC] |
| FR-RAG-002 | Embed query with **same all-MiniLM-L6-v2** |
| FR-RAG-003 | Search **Neo4j vector index**; retrieve initial **top-k** chunks |
| FR-RAG-004 | `expand_graph=true`: traverse `(:Chunk)-[:MENTIONS]->(:Entity)<-[:MENTIONS]-(:Chunk)`; **max traversal depth 2**; preserve behavior; handle **cycles** + **duplicate chunks** correctly |
| FR-RAG-005 | **Deduplicate by stable chunk_id** |
| FR-RAG-006 | **Rerank using vector similarity AND graph distance** |
| FR-RAG-007 | **Recommended (not mandated)** score: `S(c) = alpha*V(c) + beta*G(c)`; V normalized vector similarity; G normalized graph relevance; `alpha + beta = 1`; **initial `alpha=0.7`, `beta=0.3`**; `G(c)=1/(1+d(c))`, d = graph distance from an initial chunk; configurable; effectiveness evaluated [FILL/recommended] |
| FR-RAG-008 | **Retrieval response contract**: original query; initial vector results; graph-expanded results; final ranked chunks; similarity scores; graph relevance; source article ids; chunk ids; **graph-expansion status** |
| FR-RAG-009 | **Graph-expansion failure**: preserve available vector results; **report failure**; never silently present failed graph retrieval as successful graph-enhanced retrieval |

**Distance semantics** [FILL]: initial vector chunks `d=0` (`G=1`); graph-expanded `d=1` (or `2`
via a second hop) per shortest path; multiple paths → min distance; **V normalized** to [0,1]
(cosine mapped `(v+1)/2`); G already in (0,1]; normalized as recommended. **Vector-only when
`expand_graph=false`** (`G=1`, i.e. `S=V`, expansion status `DISABLED`).

### LLM generation `[DOC]`

| ID | Requirement |
|----|-------------|
| FR-RAG-010 | Connect selected LLM provider; **clean provider abstraction** (`base`, `openai`, `local`); no single-provider coupling |
| FR-RAG-011 | Structured prompt: user question; retrieved chunk text; article ids; chunk ids; **evidence-grounding instructions** |
| FR-RAG-012 | Answer **uses retrieved scientific evidence**; **no fabricated scientific claims**; **distinguishes evidence vs inference**; **indicates insufficient evidence**; **preserves traceability** to supporting articles + chunks |
| FR-RAG-013 | LLM provider **failure handled**; no silent fabrication; clear error |

### Manual comparison `[DOC]`

- **10 PubMedQA questions**; compare **expand_graph=false vs true**; table: **question id, question,
  retrieved chunk ids, generated answers, reference answers, evidence relevance, observations**;
  artifact `data/evaluation/phase3_manual_comparison.md` + `.json`. Real data; no invented results.

### Deliverable `[DOC]`

- **`rag_pipeline.py`** exposing retrieval + generation (`retrieve`, `answer`, pipeline class).

---

## 10. Phase 4 — Full evaluation  `[DOC]`

Target **~200 matching PubMedQA questions** (actual count reported; not silently expanded; fewer
reported with limitation) [DOC + FR-DATA-009].

**Per question:** retrieve (**top-10**); compare to gold; generate answer; compute retrieval
metrics; compute generation metrics; save results.

### Gold data mapping `[DOC schema]`

```json
{ "question_id": "...", "gold_article_id": "...", "gold_chunk_ids": [], "reference_answer": "..." }
```

- **Recommended initial method [DOC]**: gold relevance = chunks belonging to corresponding gold
  PubMed article; `gold_chunk_ids` = those chunk ids.
- **Clearly document article-level relevance approximation**; **do not claim manually verified
  chunk-level relevance** without manual annotation [DOC].
- `reference_answer` = PubMedQA long answer [DOC]. `question_id` = stable; `gold_article_id` =
  PubMed ID [DOC].

### Retrieval metrics `[DOC exact formulas]`

- **Recall@5** = `|Retrieved_5 ∩ Gold| / |Gold|`
- **Recall@10** = `|Retrieved_10 ∩ Gold| / |Gold|`
- **RR** = `1 / rank of first relevant result`; **MRR** = `(1/N) Σ RR_i`

### Generation metrics `[DOC]`

- **ROUGE-L**; **BERTScore**; vs PubMedQA long answers. 

### Recorded `[DOC]`

- evaluation configuration; model info; dataset version; aggregation methodology; per-question
  scores; aggregate scores. `data/evaluation/*.json` + report [FILL artifacts].

### Optional baseline `[DOC bonus]`

- **Fixed-chunk baseline** optional eval path; same questions; same references; **consistent
  conditions**; **no fabricated improvement percentages**.

### Deliverable `[DOC]`

- evaluation notebook **or** report: all metrics, results, comparisons, interpretation,
  limitations, baseline when implemented. `backend/notebooks/evaluation_report.md` +
  `data/evaluation/*`. Script `backend/scripts/evaluate.py`.

---

## 11. Phase 5 — Optimization + interactive demo  `[DOC]`

### A. Query decomposition `[DOC]`

- lightweight LLM; identify complex questions; break into relevant subquestions; **preserve
  original question**; retrieve per subquestion; **merge + deduplicate**; final answer on combined
  evidence; **basic retrieval path remains available**; **not mandatory for simple questions**
  [ID FR-OPT-001].

### B. Graph-based reranking (Neo4j GDS) `[DOC]`

| ID | Requirement |
|----|-------------|
| FR-OPT-002 | Project retrieved subgraph (chunks + entities) via GDS |
| FR-OPT-003 | **PageRank** (recommended) **or Betweenness**; **Betweenness retained as alternative** |
| FR-OPT-004 | Retrieve centrality scores; **normalize** |
| FR-OPT-005 | Rerank with retrieval relevance + centrality; centrality **supplements**, not replaces |
| FR-OPT-006 | Recommended `S_final(c) = lambda*S_retrieval(c) + (1-lambda)*C(c)`; `C` normalized; **`lambda` configurable** [FILL recommended; initial `lambda=0.7`] |

### C. Interactive application (Vue 3) `[DOC]`

User can: enter scientific questions; submit; view answers; inspect retrieved chunks; explore
retrieved knowledge graph; visualize relationships; understand evidence contribution; inspect
source article ids; observe retrieval process. Loading states; error states; empty-result states;
responsive; accessible [IDs FR-UI-*]. **No dead controls.**

**Recommended sections** [DOC]: Overview/Dashboard (overview, dataset stats, article/chunk/entity
counts, KG stats, recent queries, pipeline status); Ask Scientific Questions; Knowledge Graph
Explorer; Retrieval Pipeline; Evaluation; Dataset/Chunking. Real backend data only; clearly mark
unavailable vs fabricated. Design quality per §Frontend + NFR-MOTION + reference extraction.
Scientific identity; interactive node-edge; traversal; highlighted entities/chunks; similarity;
expansion; ranking; centrality; evidence→answer linkage.

### D. Graph visualization `[DOC]`

Nodes; edges; pan; zoom; selection; hover; highlight retrieved chunks; highlight entities;
expansion indication; centrality indication. (Cytoscape.js.)

### E. README `[DOC]`

See §README requirements in spec §22; `README.md` complete.

**Final deliverables** [DOC]: working demo; query decomposition module; graph reranking; KG
visualization; evaluation artifacts; complete README; professional GitHub-ready repo.

---

## 12. API contracts  `[recommended; not mandated]`

Base `/api/v1`. Pydantic v2 request/response; validation; consistent status codes; exception
handling; documented behavior; tests. Heavy ingestion/evaluation not blocking long sync requests
— **appropriate job pattern** (in-process background tasks + status, no distributed broker)
[FILL]; no extra infra.

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/health` | liveness |
| GET | `/api/v1/status` | readiness incl. Neo4j + model + provider status, counts |
| POST | `/api/v1/datasets/prepare` | dataset pipeline (job) |
| POST | `/api/v1/chunking/run` | run chunking strategy(ies) (job) |
| GET | `/api/v1/chunks` | list chunks (filters/paging) |
| POST | `/api/v1/graph/ingest` | ingest graph (job) |
| GET | `/api/v1/graph/stats` | graph statistics |
| GET | `/api/v1/graph/subgraph` | retrieve subgraph for viz |
| POST | `/api/v1/retrieval/query` | `retrieve(...)` |
| POST | `/api/v1/generation/answer` | grounded answer (+retrieval) |
| POST | `/api/v1/query/decompose` | query decomposition |
| POST | `/api/v1/evaluation/run` | evaluation (job) |
| GET | `/api/v1/evaluation/results` | evaluation artifacts |

Frontend uses same-origin **Vite dev proxy** (`/api` → backend) or explicit base URL; minimal CORS.

---

## 13. UI requirements `[DOC]`

- Vue 3 scientific product; premium minimal; strong typography; hierarchy; whitespace; restrained
  neutrals + accent; dark/light surfaces; subtle borders/shadows; modern cards/panels; consistent
  spacing/proportions [ref extraction].
- Motion: smooth entrance; scroll-triggered reveal; stagger; section transitions; animated text +
  counters where appropriate; subtle floating/ambient; animated diagrams; progressive storytelling;
  smooth hover; animated nav/active; fluid expand/collapse; smooth page/panel transitions;
  controlled loading; interactive response; animated background only if it helps. One animation
  lib. Smooth timing; natural easing; no abrupt; no excess; no reading interference; **reduced
  motion**; ordinary-desktop performance; no unnecessary continuous rendering.
- Interactive storytelling mapped to science: animated scientific KG intro; abstract→chunks; entity
  extraction + relationships; vector retrieval + graph expansion; evidence→LLM; answer construction.
- No sales content/pricing/CRM. Not a generic dashboard. **No fake production data.**

---

## 14. Documentation requirements `[DOC]`

- `REQUIREMENTS.md` (this file); `PLAN.md`; `README.md` (see §22 list); `.env.example`;
  architecture doc; evaluation report/notebook; API docs (FastAPI OpenAPI + `docs/API.md`);
  directory inspection summary (`docs/DIRECTORY_INSPECTION.md`).
- README must list exact working commands; only claim what's implemented + verified.

## 15. Testing requirements `[DOC]`

**Backend (min):** dataset loading+filtering; article-id mapping; metadata validation;
fixed-token; sentence-boundary; semantic clustering; chunk JSONL validation; **embedding dims
384**; entity normalization; graph schema ops; **similarity threshold `>0.85`**; batch ingestion;
retrieval; **graph expansion depth-2**; dedup; **score fusion**; query decomposition; **LLM
provider abstraction**; error handling; **Recall@5**; **Recall@10**; **MRR**; **ROUGE-L**;
**BERTScore integration**. Mocks for external services; real-Neo4j integration when available;
**no API credentials for unit tests**.

**Frontend (min):** app rendering; navigation; query submission; loading; answer display; evidence
display; graph component; empty results; API failure; evaluation metrics; responsive (where
testable).

**E2E:** Question→Embedding→Vector retrieval→Graph expansion→Reranking→LLM→Evidence display.
Passed/Failed/Skipped/Not-executed reported distinctly; **do not mark integration tests passed if
skipped**; no silently skipped tests.

## 16. Developer experience `[DOC + recommended]`

Python 3.12 venv; `pip install -r backend/requirements.txt`; `uvicorn app.main:app --reload`;
`pytest -q`; Ruff; MyPy (or equivalent); frontend `npm install`, `npm run dev`, `npm run test`,
`npm run lint`, `npm run typecheck`, `npm run build`. Docker Compose Neo4j startup/shutdown/logs/
DB access/persistent storage/plugins. Exact commands in README; **don't claim commands exist
unless configured + tested**.

## 17. Security `[DOC]`

Env vars; `.env` ignored; `.env.example`; sanitized logs; no secrets in frontend; input validation;
no hard-coded credentials; secrets audit; no `.env` commits.

## 18. Reproducibility `[DOC]`

Fixed seed; recorded model versions; dataset version; saved experiment configs; reproducible
scripts; stable IDs; deterministic where feasible.

---

## 19. Acceptance criteria `[DOC]`

Mapped to IDs; full checklist in `PLAN.md` §Acceptance + final report. Core PASS requires evidence.

DATA: FR-DATA-001..010. CHUNKING: FR-CHUNK-001..005 + outputs + plot + tests. KG: FR-GRAPH-001..010.
RETRIEVAL: FR-RAG-001..009. GENERATION: FR-RAG-010..013. EVAL: FR-EVAL-* below + Phase-4 spec.
OPT: FR-OPT-001..006. UI: FR-UI-* + §13. QUALITY: tests, lint, typecheck, build, secrets, docs, git.

### Evaluation IDs
| ID | Requirement |
|----|-------------|
| FR-EVAL-001 | ~200 matching questions subject to availability; actual count + limitation |
| FR-EVAL-002 | top-10 retrieval; compare gold |
| FR-EVAL-003 | Recall@5, Recall@10, MRR exact formulas |
| FR-EVAL-004 | ROUGE-L + BERTScore vs PubMedQA long answers |
| FR-EVAL-005 | gold mapping schema; article-level approximation documented; no false chunk-level claim |
| FR-EVAL-006 | config + model info + dataset version + aggregation + per-question + aggregate |
| FR-EVAL-007 | optional fixed baseline; consistent conditions; no fabricated improvements |
| FR-EVAL-008 | report with metrics, results, comparisons, interpretation, limitations |

### UI IDs
| ID | Requirement |
|----|-------------|
| FR-UI-001 | Vue 3 scientific app; question input; submit; answer; evidence; refs; scores; graph; traceability |
| FR-UI-002 | Knowledge Graph Explorer w/ required interactions |
| FR-UI-003 | Retrieval Pipeline visualization |
| FR-UI-004 | Evaluation display w/ all metrics + comparisons |
| FR-UI-005 | Dataset/Chunking view w/ stats + strategy comparison + inspection + embedding viz |
| FR-UI-006 | Overview/Dashboard real data; honest unavailable states |
| FR-UI-007 | premium design + motion + responsive + accessible + no dead controls |

---

## 20. Assumptions `[ASSUME]`

Documented engineering decisions where spec is silent; not new requirements. See `PLAN.md` +
final report. Highlights: Neo4j 5.26; Cytoscape.js; Motion-for-Vue; Ollama `qwen2.5:0.5b` local
default; OpenAI-compatible local provider; chunk-id scheme; distance semantics; normalization;
`lambda=0.7`; `alpha=0.7/beta=0.3`; sentence-chunk limit 256; tokenizer = model tokenizer; typed
scispacy NER; conservative normalization rules; in-process job pattern; article-level gold;
ROUGE-L via rouge_score; BERTScore default model; regex/sentencizer fallbacks; no image input →
programmatic screenshot analysis + no browser screenshot QA.

## 21. Open questions `[OPEN]`

Genuinely unresolved; **non-blocking** (safe assumptions chosen to proceed). See `PLAN.md`:
production Neo4j Enterprise vs community; hosted LLM vs local in production; exact eval-set size
actual count; whether chunk-level gold should be manually annotated; `lambda`/`alpha` final tuned
values (need real eval evidence); CI provider; license choice. No stakeholder input received;
proceeding per rule "ask only when blocking".

## 22. Dependencies `[DOC]`

See `backend/requirements.txt`, `frontend/package.json`, `docker-compose.yml`. Versions pinned;
compatibility verified by install + tests + build. Frontend reference has no reusable code assets
(inspected screenshots + live site CSS; no copying of sales content).

## 23. Risks `[DOC]`

See `PLAN.md`. Highlights: scientific_papers/pubmed_qa schema drift; scispacy model availability;
GDS version↔Neo4j match; embedding cost; BERTScore model download; no LLM key in CI (local
fallback); **no image input / no browser tool in build env** → design verified via extracted
reference tokens + automated tests, not visual screenshot diffing; article-level gold recall
ceiling; small local LLM quality for decomposition/eval.

## 24. README requirements `[DOC]` (§22 of spec)

Title; overview; problem; objectives; features; architecture diagram; tech stack; dataset;
chunking; KG schema; Neo4j config; embedding; entity extraction; retrieval; expansion; scoring;
LLM; query decomposition; graph reranking; evaluation; metrics; frontend; UI references;
install; env; backend; frontend; tests; evaluation; docker; directory structure; limitations;
assumptions; future improvements. Honesty about what's verified.

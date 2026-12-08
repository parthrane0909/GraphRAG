# GraphRAG for Scientific Literature

**Graph-based Retrieval-Augmented Generation over PubMed abstracts.** A premium, scientific AI
platform combining semantic chunking, 384-dim sentence embeddings, scientific entity extraction, a
**Neo4j** knowledge graph, vector similarity search, depth-2 graph traversal + expansion, retrieval
fusion + reranking, **GDS centrality reranking**, **query decomposition**, grounded **LLM** answer
generation, quantitative evaluation, and an interactive **Vue 3** knowledge-graph demo.

> Faithful to a five-phase spec. **No fabricated data, no fake metrics, no dead controls.** See
> `REQUIREMENTS.md` (source of truth, stable IDs), `PLAN.md`, `docs/`, `backend/notebooks/evaluation_report.md`.

---

## 1. Problem statement

Answering complex scientific questions requires evidence discovery across many abstracts and
multi-hop reasoning. Plain vector RAG misses structural relationships. GraphRAG adds a knowledge
graph + traversal + centrality to improve evidence discovery and keep answers **traceable** to
article + chunk.

## 2. Objectives

Semantic chunking (3 strategies); sentence embeddings (all-MiniLM-L6-v2, 384); scientific entity
extraction; Neo4j KG; vector search; depth-2 graph expansion; retrieval fusion + reranking;
grounded LLM; query decomposition; GDS PageRank/Betweenness reranking; quantitative evaluation;
interactive visualization; professional, tested, reproducible repo.

## 3. Features

- **Phase 1** Semantic chunking: fixed-token (**100, no overlap**) · sentence-boundary · semantic
  clustering (**all-MiniLM-L6-v2** + **HDBSCAN**/**agglomerative**, noise retained, order preserved);
  JSONL outputs; **UMAP/t-SNE** validation plots.
- **Phase 2** Neo4j KG: `(:Article)-[:HAS_CHUNK]->(:Chunk)-[:MENTIONS]->(:Entity)`;
  `(:Chunk)-[:SEMANTIC_SIMILAR]->(:Chunk)` **cosine > 0.85**; `Chunk.embedding` **384-dim cosine
  vector index**; **UNWIND** batches; transactions; retry; **MERGE**; uniqueness constraints;
  **APOC + GDS**; SciSpacy typed NER; conservative normalization.
- **Phase 3** `retrieve(query, top_k=5, expand_graph=True)`; query embed; vector top-k; **depth-2**
  `(:Chunk)-[:MENTIONS]->(:Entity)<-[:MENTIONS]-(:Chunk)`; cycle/dup handling; **dedup by chunk_id**;
  **S = αV + βG** (α=0.7, β=0.3; `G=1/(1+d)`); full contract; **expansion-failure → vector
  preserved + `FAILED`**; **LLM provider abstraction** (OpenAI | local Ollama/TGI); evidence-only
  prompt; citations; insufficient-evidence; `rag_pipeline.py`.
- **Phase 4** Evaluation: matching **PubMedQA pqa_labeled**; **~200** subject to availability
  (actual reported); **top-10**; **Recall@5/Recall@10/MRR**; **ROUGE-L**; **BERTScore**; article-level
  gold (stated); config + model + dataset version + aggregation + per-question; **optional fixed
  baseline**; **10-question manual comparison**; report.
- **Phase 5** **Query decomposition** (lightweight LLM; original preserved; merge+dedup; basic path
  kept; not mandatory for simple); **Neo4j GDS** projection; **PageRank** (+**Betweenness**);
  normalized centrality; **S_final = λS + (1−λ)C** (λ=0.7); **Vue 3** interactive app; **Cytoscape.js**
  graph (pan/zoom/select/hover/highlight/expand/centrality); loading/error/empty; responsive;
  accessible; premium motion.

## 4. Architecture diagram

See `docs/ARCHITECTURE.md`. Layered: **frontend → FastAPI routes → services → repositories /
providers → Neo4j / LLM**. `backend/rag_pipeline.py` facade. No extra DBs/brokers/microservices.

## 5. Technology stack

**Backend:** Python 3.12 · FastAPI · Pydantic v2 · Neo4j Python Driver · Sentence-Transformers
**all-MiniLM-L6-v2** · SciSpacy (`en_core_sci_sm`, `en_ner_bionlp13cg_md`) · spaCy · Hugging Face
Datasets · HDBSCAN · scikit-learn · NumPy · Pandas · rouge_score · bert_score · UMAP/t-SNE ·
matplotlib · Plotly · networkx. **LLM:** OpenAI | Ollama/TGI (local). 
**Graph DB:** **Neo4j 5.26 + APOC + GDS** + vector index. 
**Frontend:** Vue 3 · TS · Vite · Tailwind · Pinia · Vue Router · Axios · **motion-v** · **Cytoscape.js**.
**Infra:** Docker Compose. **QA:** pytest · Vitest · Ruff · mypy · vue-tsc · eslint.

Pinned versions: `backend/requirements.txt`, `frontend/package.json`. SciSpacy models via
`backend/scripts/install_models.sh`. No GPU required (CPU torch).

## 6. Dataset details  `[DOC]`

- **Abstracts:** HF **`alexaapo/scientific_papers`** subset **`pubmed`**, **5,000** sample,
  reproducible **seed=42**. *Reality (verified):* `alexaapo/scientific_papers` is not resolvable on
  the Hub; schema-identical mirror **`armanc/scientific_papers`** used; **resolved + recorded**;
  not silent. `scientific_papers` provides **no PubMed ID / title / date** → never fabricated;
  PMID **recovered** by normalized abstract match; stable `pubmed-<sha1[:16]>` id; missing metadata
  null + audited. See `docs/DIRECTORY_INSPECTION.md`.
- **QA:** **`pubmed_qa`** (`qiaojin/PubMedQA`, `pubmed_qa` alias) **`pqa_labeled`**, filtered to
  **matching PubMed IDs** in selected 5000; **actual count reported**; not silently expanded.
- **Audit:** `backend/data/processed/dataset_audit.json` + `dataset_config.json`; total source,
  selected, matching, missing ids, missing metadata, usable eval, seed, versions.
- **Phase-4 reality + limitation:** a reproducible random 5,000-sample from a PMID-less source
  yields ~no matching PubMedQA; matching machinery verified on real PubMedQA; **n=0 reported** for
  the strict run; target ~200 **subject to availability**. Not faked. (Full detail in eval report.)

## 7. Chunking strategies

| Strategy | Config | Output |
|----------|--------|--------|
| **fixed_token** | exactly **100 tokens, no overlap** | `data/chunks/fixed_token.jsonl` |
| **sentence** | sentence boundaries; merge till limit (default 256); order + final chunk kept | `data/chunks/sentence.jsonl` |
| **semantic** | embed every sentence (384); **HDBSCAN** (default) or **agglomerative**; cluster→chunk; sentence idx kept; order restored; **noise retained** | `data/chunks/semantic.jsonl` |

Consistent tokenizer (model tokenizer). Required JSONL `{article_id, chunk_id, text, strategy}`;
provenance separate. **chunk_id = `{article_id}::{strategy}::{seq}`**. `chunker.py` CLI.
Provenance + clustering params stored. **Validation plots** (`embedding_projection.png`,
`strategy_comparison.png`).

## 8. Knowledge graph schema  `[DOC]`

```cypher
(:Article {article_id, title, pub_date})
(:Chunk   {chunk_id, text, embedding})       // embedding LIST<FLOAT> dim 384
(:Entity  {name, type})
(:Article)-[:HAS_CHUNK]->(:Chunk)
(:Chunk)-[:MENTIONS]->(:Entity)
(:Chunk)-[:SEMANTIC_SIMILAR]->(:Chunk)       // cosine STRICTLY > 0.85
```
Constraints: `article_id`, `chunk_id`, `(name,type)` unique. 

## 9. Neo4j configuration

Docker (see `docker-compose.yml`): `neo4j:5.26-community`, `NEO4J_PLUGINS=["apoc","graph-data-science"]`,
unrestricted `gds.*,apoc.*`, persistent `neo4j-data`. Vector index (Neo4j 5.26 verified syntax):
```cypher
CREATE VECTOR INDEX chunk_embedding_index IF NOT EXISTS FOR (c:Chunk) ON (c.embedding)
OPTIONS { indexConfig: { `vector.dimensions`: 384, `vector.similarity_function`: 'cosine' } }
```
Bolt `localhost:7687`, UI `localhost:7474`, env `NEO4J_URI/USER/PASSWORD/DATABASE`. GDS 2.13 + APOC
5.26 verified (`RETURN gds.version()`, `apoc.version()`).

## 10. Embedding model

`sentence-transformers/all-MiniLM-L6-v2`, **384-dim**, reused singleton, batched, validated, no
recompute. Same model for sentences, chunks, query. Normalized cosine. CPU torch.

## 11. Entity extraction

SciSpacy **`en_ner_bionlp13cg_md`** typed NER (GENE_OR_GENE_PRODUCT, DISEASE, SIMPLE_CHEMICAL,
ORGANISM, …); sentence splitting `en_core_sci_sm`; spaCy `en_core_web_sm` fallback; regex last
resort. **Conservative normalization:** trim, collapse ws, strip punctuation, remove leading
article + possessive, case-fold; no aggressive merging; empty dropped. No entity-degree cutoff.

## 12. Retrieval workflow  `[DOC]`

1. Embed query (same model). 2. **Neo4j vector index** top-k (`top_k=5`). 3. **`expand_graph`**:
depth-**2** `(:Chunk)-[:MENTIONS]->(:Entity)<-[:MENTIONS]-(:Chunk)`; cycles + dups removed.
4. **dedup** stable `chunk_id`. 5. **rerank**. Output contract (see `docs/API.md`).
**Phase 3:** `rag_pipeline.retrieve(query, top_k=5, expand_graph=True)`.

## 13. Graph expansion  `[DOC]`

Pattern preserved; **max depth 2**; distance d (0 seed;1;2); shortest-path min; cycle-safe. On
failure → **`graph_expansion_status=FAILED`**, vector results preserved, error reported; `DISABLED`
/`SUCCESS`/`EMPTY` otherwise. No entity-degree cutoff; no silent success.

## 14. Scoring methodology

**Retrieval (recommended, configurable, α+β=1):** `S(c)=α·V(c)+β·G(c)`, **α=0.7 β=0.3**.
`V` normalized cosine `(cos+1)/2∈[0,1]`. `G(c)=1/(1+d)`, `G∈(0,1]`. Sorted desc.
**Centrality (Phase 5, configurable λ):** `S_final(c)=λ·S_retrieval(c)+(1−λ)·C(c)`, `C` normalized
[0,1], **λ=0.7**; supplements, doesn't replace. **Not** claimed as PDF-mandated numbers.
**Query decomposition** merges + dedups across subquestions; original retrieval still included.

## 15. LLM integration

`providers.llm.base.LLMProvider`; `OpenAIProvider` (`OPENAI_API_KEY`, base_url, model); `LocalProvider`
(**Ollama** `localhost:11434/v1` or **TGI** `/v1`; no key); `LLM_PROVIDER=openai|local`. 
**No hard-coded credentials.** Structured evidence prompt (question + chunks + article_id +
chunk_id + grounding rules): use retrieved only; no fabrication; **evidence vs inference**;
**insufficient evidence**; **traceable citations `[article_id::chunk_id]`**. LLM failure →
`LLMProviderError`. **Query decomposition** uses same provider, lightweight model; safe fallback.
**Nothing fabricated on provider error.**

## 16. Query decomposition

`POST /api/v1/query/decompose` + `GraphRAGPipeline.answer(decompose=true)`. Simple questions
**not** decomposed (heuristic + LLM); complex → ≤4 subquestions; **original preserved**; retrieve
each; **merge + dedup**; grounded final answer; **basic retrieval path retained**; LLM error →
fallback to basic.

## 17. Graph reranking  `[DOC]`

Neo4j **GDS**. Project retrieved subgraph (chunks + entities + MENTIONS/SEMANTIC_SIMILAR).
**PageRank** (recommended) or **Betweenness** (`CENTRALITY_ALGORITHM`). Normalized `C`. `S_final`.
Graph centrality supplements retrieval. `GraphRerankingService`.

## 18. Evaluation methodology  `[DOC]`

`scripts/evaluate.py`. Matching PubMedQA → **top-10** → gold (**article-level**: `gold_chunk_ids` =
article's chunks; **not** manually-verified chunk relevance) → generate → metrics. **Recall@5**,
**Recall@10**, **MRR**, **ROUGE-L**, **BERTScore**. Gold schema `{question_id, gold_article_id,
gold_chunk_ids, reference_answer}`. reference=PubMedQA long answer. **Config + model + dataset
version + aggregation + per-question + aggregate.** **~200 subject to availability; actual `n`.**
**Optional fixed baseline**; consistent; no fabricated improvement. `docs/...evaluation_report.md`.
**Honest matching limitation** (PMID-less source). Metric correctness + real matching verified by
tests; absolute numbers from real runs only.

## 19. Metrics reference

`Recall@k=|R_k∩G|/|G|` · `RR=1/rank_first` · `MRR=mean(RR)` · `ROUGE-L F1` · `BERTScore F1`. Frontend
shows real values or `—`, never invented.

## 20. Frontend functionality

**Overview/Landing** (animated scientific KG + storytelling, no sales) · **Dashboard** (real stats,
pipeline status, recent queries; honest unavailable) · **Ask** (question, top_k, expand, decompose,
centrality; answer; evidence; scores; citations; source ids; subquestions; loading/error/empty;
retrieval phase) · **Knowledge Graph Explorer** (Cytoscape; pan/zoom/select/hover/highlight/
expansion; inspect node; real subgraph) · **Pipeline** (steps + scoring) · **Evaluation** (all
metrics + per-question + config + Phase-3 comparison; honest empty) · **Dataset & Chunking**
(strategies; chunk inspection; filter; counts). Router; Pinia; responsive; accessible; light/dark;
`prefers-reduced-motion`; **motion-v**; smooth transitions; staggered reveals; animated counters.

## 21. UI design references

Reference: **Dribbble shot 27838632 "Sales Tech Startup Website"** (designer **Eloqwnt**) +
live `https://vision-ten-alpha.vercel.app/`. **Local supplied screenshots = primary** visual
reference. We reproduce **visual language + motion quality**, **not** sales content. Extracted:
premium minimal; **Aspekta + DM Mono**; light `#f4f4f5`/dark `#121316`; ink scale; **accent
`#d5001c`**; green/amber; hairlines; **28px radius**; subtle shadows; CTA; light/dark;
scroll reveals; stagger; counters; animated diagrams; smooth transitions; `prefers-reduced-motion`.
**Honest note:** this environment has **no image input** + no browser tool; screenshots inspected
**programmatically** (OCR+boxes+color) + live reference CSS extracted; **Aspekta** extracted from
reference; verified with **headless Chrome render + automated component tests + production build**,
not pixel-diffing. Scientific adaptation (no sales/pricing/CRM). See `docs/DIRECTORY_INSPECTION.md`.

## 22. Installation

**Prereqs:** Python **3.12**, Node **20**, Docker, (optional GPU not needed). 

```bash
git clone <repo> GraphRAG && cd GraphRAG
cp .env.example .env                       # Docker + shared vars; NEVER commit .env
cp backend/.env.example backend/.env       # backend vars; match NEO4J_PASSWORD
# Set a local NEO4J_PASSWORD in both files. Set LLM_PROVIDER=local in backend/.env.
# infra
docker compose up -d neo4j                 # +APOC +GDS; persistent volume
docker compose --profile llm up -d          # optional Ollama
docker compose exec ollama ollama pull qwen2.5:0.5b   # if using profile
```

**Backend**
```bash
python3.12 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
bash backend/scripts/install_models.sh      # scispacy + spacy models
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API `http://localhost:8000`, docs `/docs`.

**Frontend**
```bash
cd frontend && npm install && npm run dev   # http://localhost:5185 (proxies /api → :8010)
```
`VITE_API_TARGET` defaults to `http://localhost:8010` and overrides the Vite proxy target; `frontend/.env.example` shows it. Restart Vite after changing it.
Vite reads `frontend/.env`, not `backend/.env`. No API key belongs in frontend.

### If another application uses the ports (HTTP 401 or wrong app)

GraphRAG has **no authentication token**. A 401 `Authentication required` usually means `/api`
is reaching another service, not GraphRAG. Port `8000`, in particular, is not assumed to belong
to GraphRAG; the checked-in target is **8010**. **Do not disable another application's security.**
Identify listeners (`ss -ltnp`, `curl -i http://localhost:8010/api/v1/health`), then either stop
only services you started or choose free ports. Nothing in this repo kills existing services.

```bash
# backend
cd backend && source .venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8010

# frontend, proxy to GraphRAG on 8010 (separate terminal)
cd frontend
npm run dev -- --host 127.0.0.1 --port 5185 --strictPort
```
Set `VITE_API_TARGET=http://localhost:8010` only when FastAPI listens on another local target.
On Windows use `set VITE_API_TARGET=http://localhost:8010` before `npm run dev`.
Verify `GET /api/v1/health` returns `app: GraphRAG for Scientific Literature`, not another app.
Likewise Vite `strictPort` prevents silently opening a port with an unintended proxy.

**Ollama inside Docker.** A host-run backend uses `LOCAL_LLM_BASE_URL=http://localhost:11434/v1`.
A backend container on the Compose `llm` profile uses `http://ollama:11434/v1`, not `localhost`.

## 23. Cloudflare Tunnel + production serving

**Complete guide:** `docs/DEPLOY_CLOUDFLARE.md`.

Expose **only** the frontend on `localhost:5185`. Frontend `/api/*` is proxied to local FastAPI
`localhost:8010`; FastAPI reaches local Neo4j `localhost:7687` and Ollama `localhost:11434`.
**Do not** tunnel FastAPI, Ollama, Neo4j Browser, Neo4j Bolt, or port `8000`. No app login is
added; use **Cloudflare Access** for private demonstrations.

### Temporary Quick Tunnel (development / demonstration)

```bash
cloudflared tunnel --url http://localhost:5185
```

Open the printed `https://<random>.trycloudflare.com`. It is ephemeral; no stable domain, uptime
guarantee, or automatic Cloudflare Access. Stop with Ctrl+C. Vite narrowly allows
`.trycloudflare.com`; host validation is not disabled. No `VITE_API_TARGET` change is needed for
public `/api` because calls are same-origin. **Ctrl+C shutdown; do not run `docker compose down -v`.**

### Named Cloudflare Tunnel (stable domain + Access)

```bash
cloudflared tunnel login
cloudflared tunnel create graphrag
cloudflared tunnel route dns graphrag graphrag.example.com   # replace with your domain
cloudflared tunnel run graphrag
```

Outside-repo `$HOME/.cloudflared/config.yml` ingress maps your hostname to `http://localhost:5185`
plus `http_status:404`. Credentials remain in `$HOME/.cloudflared`, not Git. No real token or
private domain is supplied. Configure a Cloudflare Access application + deny-by-default policy
(allow intended users + MFA; short session). Public same-origin `/api` needs no CORS `*`; don't
add FastAPI to tunnel ingress. See guide for full configuration and secret-safe placeholders.

### Production

```bash
cd frontend && npm run build
```

Serve `frontend/dist` with Nginx/Caddy/another production static server on loopback `5185`.
Proxy `/api/*` to `http://127.0.0.1:8010`, preserve `/api`, `Host`, `X-Forwarded-*`, and SPA
`index.html` fallback. Point Cloudflare named tunnel only to this frontend. **Do not expose
`npm run dev`.** `vite preview` + proxy exists only for staging; it is not recommended production.

### Streaming + shutdown

Current app uses JSON request/response only: **no SSE, WebSockets, or LLM streaming**. No special
Cloudflare streaming configuration is needed. If added, test actual tunnel buffering, reconnects,
timeouts, WebSockets and Access. Shutdown Ctrl+C cloudflared/frontend/FastAPI; `docker compose
stop` or `docker compose down` **without `-v`** preserves infrastructure data; never delete Neo4j
volumes.

## 24. Environment configuration

`.env.example` → `.env`. **No secrets in code/frontend; `.env` git-ignored.** Key vars:
`NEO4J_URI/USER/PASSWORD/DATABASE`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION=384`,
`SEMANTIC_SIMILARITY_THRESHOLD=0.85`, `VECTOR_INDEX_NAME`, `LLM_PROVIDER=local|openai`,
`LLM_MODEL`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL`, `LOCAL_LLM_BASE_URL`,
`LOCAL_LLM_MODEL`, `FIXED_CHUNK_TOKENS=100`, `FIXED_CHUNK_OVERLAP=0`, `SENTENCE_CHUNK_TOKEN_LIMIT`,
`SEMANTIC_*`, `RETRIEVAL_TOP_K=5`, `GRAPH_EXPANSION_DEPTH=2`, `FUSION_ALPHA=0.7`, `FUSION_BETA=0.3`,
`CENTRALITY_LAMBDA=0.7`, `CENTRALITY_ALGORITHM`, `RANDOM_SEED=42`, `DATASET_SAMPLE_SIZE=5000`,
`EVAL_SAMPLE_SIZE=200`, dataset names, `CHUNKING_STRATEGY`. `HF_TOKEN` optional. Frontend `VITE_API_TARGET` controls the Vite `/api` proxy; no `VITE_*` secrets.

## 25. Data pipeline (exact commands)

```bash
cd backend && source .venv/bin/activate
python scripts/download_dataset.py
python scripts/prepare_dataset.py                 # 5000 + matching audit -> data/processed
python scripts/chunker.py --strategy all          # 3 JSONL + provenance -> data/chunks
python scripts/visualize_chunks.py                # UMAP validation plots
python scripts/build_graph.py --chunks-name semantic   # Neo4j ingest + validate
python scripts/manual_comparison.py               # Phase 3: 10-question on/off
python scripts/evaluate.py                         # Phase 4: matching PubMedQA + metrics
python scripts/evaluate.py --baseline fixed_token  # optional baseline
```
**Phase-4 matching caveat:** see §6 + eval report; actual `n` reported.

## 26. Running tests

```bash
# backend
cd backend && source .venv/bin/activate && pytest -q
ruff check app scripts rag_pipeline.py
mypy app rag_pipeline.py
# frontend
cd frontend && npm run test && npm run lint && npm run typecheck && npm run build
```
**Real-Neo4j integration + E2E** run when Neo4j is up (not skipped-silently; reported).
**No API keys needed** for unit tests. **Passed/Failed/Skipped/Not-executed** distinguished.

## 27. Docker commands

```bash
docker compose up -d neo4j                  # start; persistent volume; APOC+GDS
docker compose --profile llm up -d          # + Ollama
docker compose logs -f neo4j                # logs
docker compose down                         # stop (keep data)
docker compose down -v                      # DESTROY data (explicit!)
# Neo4j UI http://localhost:7474 ; Bolt bolt://localhost:7687 ; neo4j / $NEO4J_PASSWORD
# plugin check:
docker exec graphrag-neo4j cypher-shell -u neo4j -p "$NEO4J_PASSWORD" "RETURN gds.version(), apoc.version()"
```

## 28. Project directory structure

```
GraphRAG/
├── REQUIREMENTS.md PLAN.md README.md .env.example .gitignore docker-compose.yml
├── docs/  DIRECTORY_INSPECTION.md ARCHITECTURE.md API.md
├── backend/
│   ├── app/{api/routes,core,models,services,providers/llm,repositories,schemas}
│   ├── rag_pipeline.py
│   ├── scripts/  download_dataset prepare_dataset chunker build_graph visualize_chunks
│   │             evaluate manual_comparison install_models
│   ├── tests/{unit,integration,e2e}  notebooks/evaluation_report.md
│   ├── data/{raw,processed,chunks,evaluation}
│   ├── requirements.txt .env.example ruff.toml mypy.ini pytest.ini
├── frontend/src/{components,views,layouts,router,stores,services,composables,types,animations,styles,assets}
```

## 29. Known limitations

See `REQUIREMENTS.md` + `backend/notebooks/evaluation_report.md`. Notably:
- `alexaapo/scientific_papers` not on Hub → schema-identical `armanc` mirror (recorded, not silent).
- `scientific_papers[pubmed]` **no PubMed ID/title/date** → null + PMID recovery + audit; **matching
  PubMedQA can be ~0 for random 5000**; **actual `n` reported; ~200 target subject to availability**;
  metric machinery + real matching verified; **no fabricated metrics**.
- **Article-level gold** (not manually chunk-annotated).
- **Small local LLM** (`qwen2.5:0.5b`) quality < hosted; provider-agnostic; no key required;
  provider failure handled. Real generation quality depends on model.
- **No image input / no browser tool** in this environment → programmatic screenshot analysis +
  headless render + tests; not pixel-diff. No claim of visual QA beyond what's verified.
- **Semantic clustering per article**; HDBSCAN noise retained; results data-dependent.
- GDS community tier; projection per request; no multi-user; in-process jobs (not distributed).
- Neo4j required for retrieval; honest unavailable states; no relational DB.

## 30. Assumptions & recommended fills

See `REQUIREMENTS.md` §20/§21 + `PLAN.md`. Recommended (not PDF-mandated): α=0.7/β=0.3, `G=1/(1+d)`,
λ=0.7, `1/(1+d)`, chunk-id scheme, distance semantics, V normalization, sentence-limit 256,
model tokenizer, typed scispacy + conservative norm, Ollama `qwen2.5:0.5b`, OpenAI-compatible local,
in-process jobs, Cytoscape, motion-v, article-level gold, noise→singleton, seed=42, Neo4j 5.26,
mirror fallback, PMID recovery, honest matching reporting. **Documented values preserved exactly**:
5000; 3 strategies; 100/0; MiniLM-L6-v2; 384; Neo4j; APOC; GDS; **0.85**; schema; `top_k=5`;
**depth 2**; metrics; phases.

## 31. Future improvements

Manually annotate chunk-level gold; richer entity typing + disambiguation; learn α/β/λ; reranker
model; streaming; auth; CI; pgvector comparison (not added); incremental ingestion; caching;
multi-LLM routing; user feedback. **Open questions** in `REQUIREMENTS.md` §21.

## License / reproducibility

Seed=42; pinned deps; recorded model + dataset + config; saved artifacts. (License: choose before
publishing — see Open Questions.)

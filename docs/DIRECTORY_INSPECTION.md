# Directory Inspection Summary

**Inspected:** 2026-12-05, before any implementation.
**Working directory:** `/home/parthrane/Parth/Internship/GraphRAG`

## 1. Existing files and folders

The directory contains **no source code, no package manifests, no build configuration, no
documentation, no environment files, no Git repository**. The only pre-existing assets are nine
PNG screenshots (`Pasted image.png`, `Pasted image (2).png` … `Pasted image (9).png`), all
897×574 RGBA. Nothing was created or modified before this inspection.

## 2. Git repository status

- `git status` → *fatal: not a git repository*; no `.git` directory.
- No existing branch, no history, no uncommitted user work to preserve.
- A fresh repository will be initialized only after requirements documentation exists, and
  nothing else in the workspace will be touched (per Git safety rules).

## 3. Existing frontend / backend implementations

None. No `package.json`, `vite.config.*`, `requirements.txt`, `pyproject.toml`, `.env*`,
`docker-compose.*`, or `src/`. Backend and frontend will be created from scratch.

## 4. Package managers and dependency files

None present. We will create:

- Backend: Python 3.12 virtual environment + `backend/requirements.txt` (pip), per spec.
- Frontend: `frontend/package.json`, npm lockfile, Node 20 runtime available.
- Container infra: `docker-compose.yml` (Neo4j 5.26-community + APOC + GDS; Ollama optional profile).

## 5. Runtime environment discovered

- Python 3.12.3; `uv` available; `pip` 24.0 bootstrapped inside venv.
- Node.js v20.20.2, npm 10.8.2.
- Docker Engine 29.9.3, daemon running. Pulled `neo4j:5.26-community`, `ollama/ollama`.
  (A pre-existing unrelated `pgvector` container on port 5433 exists and will not be touched.)
- Network access to PyPI, Hugging Face, GitHub, Docker Hub confirmed.
- Neo4j 5.26 + APOC + GDS container started for verification (`graphrag-neo4j`), bolt `localhost:7687`.
- Local LLM: Ollama (docker `graphrag-ollama`, `localhost:11434`) with `qwen2.5:0.5b` pulled for
  a fully local, credential-free demo. No OpenAI key is required; provider is configurable.

## 6. Screenshot / design-asset inspection

**Honest limitation:** this AI model has **no image-input capability** (the harness returned
"this model does not support image input"), so the screenshots cannot be inspected visually by
me. As a substitute, every supplied screenshot was inspected **programmatically**:

- **OCR text + layout**: `rapidocr_onnxruntime` run on all 9 PNGs, bounding boxes extracted in
  reading order. Confirms the reference is the **"Vision by Eloqwnt"** sales-tech site
  (Dribbble shot 27838632 / live https://vision-ten-alpha.vercel.app/).
- **Color analysis**: dominant-color histograms + corner sampling per image. Light canvas
  ≈ `#f2f2f2`; dark inverted sections ≈ `#111112`/`#121316`; near-white cards `#fff`;
  muted neutrals; restrained **accent red `#d5001c`**; hairline borders.
- **Reference site study**: fetched https://vision-ten-alpha.vercel.app/ (1.6 MB HTML) and
  extracted its real design system. Key facts:
  - **Typography:** `Aspekta` (self-hosted woff2) display + `DM Mono` (Google Fonts) for labels.
  - **Surfaces:** light `--bg #f4f4f5` / `--card #fff` / `--field #f4f4f5`; dark inverted
    `--inv-bg #121316` / `--inv-card #1d1e22`; `--pane #ebebed`; `theme-color #09090b`;
    runtime light/dark toggle (`localStorage` key, `data-theme` attribute).
  - **Ink scale:** `--ink #08080a`, `--ink-2 #373e49`, `--ink-3 #4b515b`, `--mut #646b76`.
  - **Accent:** `--acc #d5001c` + soft tints; `--green #4f8a3a`, `--amber #a8740a`.
  - **CTA:** `--cta #111`, hover `#2a2b2f`, ink `#fff`.
  - **Radius/shadow:** `--r-xl 28px`; `--shadow 0 1px 2px rgba(8,8,10,.04)`; `--pop 0 24px 60px rgba(8,8,10,.10)`.
  - **Motion:** scroll-driven reveals, staggered groups, animated counters, animated "orb",
    smooth section transitions, `data-theme` crossfade; reduced-motion friendly structure.
  - **Sections observed:** distinctive intro → hero → interactive demo → "Usual way vs Vision"
    comparison → "What it does" (cards, 02/05 paging) → "How it works" (Close/Prove/Give/Listen)
    → "Who it's for" → animated panels → "Behind the orb" → footer CTA. This maps to our
    scientific storytelling requirement (chunks → entities → retrieval → evidence → answer).

**Frontend design conclusion (binding):** reproduce the reference's *visual language and motion
quality*, **not** its sales content. No sales pages, no pricing, no CRM features. The app is a
scientific GraphRAG platform. Where pixel-exact fidelity cannot be verified without image
input, we match the extracted tokens above. Browser-level screenshot QA is not possible in this
environment (no image viewing + no browser tool); we verify with headless render smoke tests,
DOM assertions, production builds, and automated component tests instead. See `PLAN.md` risks.

## 7. Directory inspection conclusion

Clean slate. Nothing to preserve, nothing to migrate. We can initialize Git, create
`REQUIREMENTS.md`, `PLAN.md`, then build `backend/`, `frontend/`, `docs/`, `docker-compose.yml`.

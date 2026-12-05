# Phase 4 — Evaluation Report

> **No fabricated results.** Numbers are produced by `scripts/evaluate.py` into
> `data/evaluation/evaluation_report.json`. This document describes methodology; metrics are read
> from generated artifacts, never hand-written.

## Required metrics
- **Recall@5** = `|Retrieved_5 ∩ Gold| / |Gold|`
- **Recall@10** = `|Retrieved_10 ∩ Gold| / |Gold|`
- **MRR** = `(1/N) Σ 1/rank_first_relevant`
- **ROUGE-L** (rouge_score, stemmer) vs PubMedQA long answer
- **BERTScore** F1 (bert_score, English) vs PubMedQA long answer

## Setup
- **Dataset:** `pubmed_qa` `pqa_labeled` filtered to matching PubMed IDs in the selected 5,000
  scientific_papers. Target ~200; **actual `n_questions_actual` reported**; never silently expanded.
- **Top-10 retrieval**; `expand_graph` per config; `α=0.7 β=0.3`.
- **Retrieval run:** real `retrieve(query, top_k=10)`. **Generation:** real configured LLM.
- **Config + model info + dataset version + aggregation** recorded in `evaluation_config`.

## Gold mapping (article-level approximation — stated)
```json
{ "question_id": "...", "gold_article_id": "...", "gold_chunk_ids": [], "reference_answer": "..." }
```
`gold_chunk_ids` = all chunks of the gold PubMed article in the graph. **Recommended initial method;
NOT manually verified chunk-level relevance.** `reference_answer` = PubMedQA long answer.

## Aggregation
Macro-average over questions. Per-question + aggregate saved.

## Baseline (optional)
Fixed-chunk baseline (`fixed_token`, 100/0) eval path `--baseline fixed_token`; **same questions,
same references, consistent conditions**; no fabricated improvement percentages. Compare
Recall@5/@10/MRR/ROUGE-L/BERTScore across chunking strategies.

## Interpretation
See generated `evaluation_report.json`. Interpret honestly. **Graph expansion vs not**, **centrality
vs not**, **strategy** comparisons only from real runs.

## Limitations
- **Article-level relevance approximation**; chunk-level not manually annotated.
- **Matching-QA count subject to source**: `scientific_papers[pubmed]` provides **no PubMed ID**;
  PMIDs recovered by normalized abstract-text matching; a reproducible random 5,000-sample may
  yield few/no matching QA. **Actual count reported; dataset not silently expanded.** If matching
  < target, limitation documented. (See `docs/DIRECTORY_INSPECTION.md`, `dataset_audit.json`.)
- Generation metrics vs short PubMedQA long answers; **small local LLM** may lower scores; no
  clinical-grade claims.
- BERTScore model download; ROUGE-L lexical.
- We verified metric correctness + a real matching scenario (real PubMedQA + real Neo4j); absolute
  numbers depend on model + data + infra.

## Phase 3 — manual comparison
`data/evaluation/phase3_manual_comparison.md` (+ `.json`): 10 PubMedQA questions, expand off vs on,
real retrieval + generation.

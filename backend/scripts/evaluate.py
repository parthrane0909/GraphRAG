"""evaluate.py — Phase 4 full evaluation.

Matching PubMedQA -> top-10 retrieval -> gold (article-level) -> generate ->
Recall@5/Recall@10/MRR/ROUGE-L/BERTScore -> save per-question + aggregate + config + limitations.
Optional fixed-chunk baseline path. No fabricated results.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.repositories.neo4j_repository import Neo4jRepository  # noqa: E402
from app.services.evaluation_service import (  # noqa: E402
    QuestionScore,
    aggregate,
    bert_score_batch,
    recall_at_10,
    recall_at_5,
    reciprocal_rank,
    rouge_l,
)
from app.services.llm_service import get_llm_provider  # noqa: E402
from rag_pipeline import GraphRAGPipeline  # noqa: E402


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def gold_chunks_for_article(repo: Neo4jRepository, article_id: str, chunk_prefix_filter: str | None = None) -> list[str]:
    rows = repo.run(
        "MATCH (a:Article {article_id: $id})-[:HAS_CHUNK]->(c:Chunk) RETURN c.chunk_id AS chunk_id",
        {"id": article_id},
    )
    ids = [r["chunk_id"] for r in rows]
    if chunk_prefix_filter:
        ids = [i for i in ids if chunk_prefix_filter in i]
    return ids


async def run_eval(args) -> dict:
    s = get_settings()
    matching = read_jsonl(args.matching or (s.data_dir / "processed" / "matching_pubmedqa.jsonl"))
    if args.limit:
        matching = matching[: args.limit]

    repo = Neo4jRepository()
    pipe = GraphRAGPipeline(repo=repo, provider=get_llm_provider())

    scores: list[QuestionScore] = []
    retrieved_lists: list[list[str]] = []
    gold_lists: list[set[str]] = []
    chunk_filter = "::fixed_token::" if args.baseline == "fixed_token" else None

    for q in matching:
        gold_article = str(q.get("gold_article_id"))
        reference = str(q.get("reference_answer") or "")
        question = str(q.get("question") or "")
        qid = str(q.get("question_id"))
        gold_chunks = q.get("gold_chunk_ids") or gold_chunks_for_article(repo, gold_article, chunk_filter)
        gold_set = set(gold_chunks)

        retrieval = pipe.retrieve(question, top_k=10, expand_graph=not args.baseline_disable_expand and not args.baseline)
        retrieved_ids = retrieval.chunk_ids

        gen = await pipe.answer(question, top_k=10, expand_graph=not args.baseline_disable_expand and not args.baseline)
        generated = gen.answer

        sc = QuestionScore(
            question_id=qid, gold_article_id=gold_article, n_gold_chunks=len(gold_set),
            n_retrieved=len(retrieved_ids),
            recall_at_5=recall_at_5(retrieved_ids, gold_set),
            recall_at_10=recall_at_10(retrieved_ids, gold_set),
            reciprocal_rank=reciprocal_rank(retrieved_ids, gold_set),
            rouge_l=rouge_l(generated, reference),
            retrieved_chunk_ids=retrieved_ids, gold_chunk_ids=sorted(gold_set),
            generated_answer=generated, reference_answer=reference,
        )
        scores.append(sc)
        retrieved_lists.append(retrieved_ids)
        gold_lists.append(gold_set)

    # BERTScore batch (one model load)
    if scores and not args.skip_bertscore:
        try:
            f1 = bert_score_batch([s.generated_answer for s in scores], [s.reference_answer for s in scores])
            for sc, val in zip(scores, f1):
                sc.bert_score = val
        except Exception as exc:  # noqa: BLE001
            logger_err = f"BERTScore failed: {exc}"
            print(logger_err, file=sys.stderr)

    summary = aggregate(scores, retrieved_lists, gold_lists)
    report = {
        "evaluation_config": {
            "dataset": "pubmed_qa/pqa_labeled filtered to matching PubMed IDs in selected 5000",
            "sample_target": s.eval_sample_size, "n_questions_actual": len(scores),
            "top_k_retrieval": 10, "expand_graph": not args.baseline_disable_expand and not args.baseline,
            "fusion_alpha": s.fusion_alpha, "fusion_beta": s.fusion_beta,
            "baseline": args.baseline or None,
            "chunking_strategy": s.chunking_strategy, "seed": s.random_seed,
            "embedding_model": s.embedding_model, "embedding_dimension": s.embedding_dimension,
            "llm_provider": s.llm_provider, "llm_model": s.llm_model,
            "semantic_similarity_threshold": s.semantic_similarity_threshold,
        },
        "gold_mapping": {
            "method": "article-level: gold_chunk_ids = chunks of gold PubMed article in graph",
            "note": "recommended initial method; NOT manually verified chunk-level relevance",
        },
        "aggregate": summary,
        "per_question": [s.to_dict() for s in scores],
        "limitations": [
            "article-level relevance approximation; not manually annotated chunk-level relevance",
            "matching QA count subject to scientific_papers lacking PubMed IDs; actual count reported",
            "generation metrics vs PubMedQA long answers; small local LLM may lower scores",
        ],
    }
    return report


def main(argv: list[str] | None = None) -> int:
    s = get_settings()
    p = argparse.ArgumentParser()
    p.add_argument("--matching", type=Path, default=None)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--out", type=Path, default=s.eval_output_dir / "evaluation_report.json")
    p.add_argument("--baseline", default=None, choices=[None, "fixed_token"], help="optional fixed-chunk baseline")
    p.add_argument("--baseline-disable-expand", action="store_true")
    p.add_argument("--skip-bertscore", action="store_true")
    args = p.parse_args(argv)

    report = asyncio.run(run_eval(args))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("AGGREGATE", json.dumps(report["aggregate"], indent=0))
    print("n_questions_actual", report["evaluation_config"]["n_questions_actual"])
    print("Wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

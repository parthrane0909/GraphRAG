"""chunker.py — Phase 1 CLI. Produce strategy-specific JSONL chunk files.

Usage:
  python scripts/chunker.py --strategy all --sample-size 5000
  python scripts/chunker.py --strategy semantic --clusterer agglomerative
  python scripts/chunker.py --strategy fixed_token --input data/processed/selected_abstracts.jsonl

Fixed baseline = exactly 100 tokens, no overlap. Emits required fields
{article_id, chunk_id, text, strategy}; provenance stored separately in .provenance.jsonl.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.models.article import Article  # noqa: E402
from app.services.chunking_service import (  # noqa: E402
    FIXED_TOKEN,
    SEMANTIC,
    SENTENCE,
    ChunkingConfig,
    ChunkingService,
)

STRATEGY_FILES = {FIXED_TOKEN: "fixed_token", SENTENCE: "sentence", SEMANTIC: "semantic"}


def load_articles_from_jsonl(path: Path) -> list[Article]:
    articles = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                articles.append(Article(**json.loads(line)))
    return articles


def write_jsonl(chunks, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c.required(), ensure_ascii=False) + "\n")


def write_provenance(chunks, path: Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c.model_dump(), ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    s = get_settings()
    p = argparse.ArgumentParser(description="Semantic chunking pipeline")
    p.add_argument("--strategy", default="all", choices=["all", FIXED_TOKEN, SENTENCE, SEMANTIC])
    p.add_argument("--input", type=Path, default=s.data_dir / "processed" / "selected_abstracts.jsonl")
    p.add_argument("--output-dir", type=Path, default=s.chunk_output_dir)
    p.add_argument("--sample-size", type=int, default=None, help="limit articles (for smoke runs)")
    p.add_argument("--clusterer", default=s.semantic_clusterer, choices=["hdbscan", "agglomerative"])
    p.add_argument("--n-clusters", type=int, default=None)
    args = p.parse_args(argv)

    articles = load_articles_from_jsonl(args.input)
    if args.sample_size:
        articles = articles[: args.sample_size]
    print(f"Loaded {len(articles)} articles from {args.input}")

    svc = ChunkingService()
    cfg = svc.config_from_settings()
    cfg.semantic_clusterer = args.clusterer
    if args.n_clusters is not None:
        cfg.semantic_n_clusters = args.n_clusters

    strategies = [FIXED_TOKEN, SENTENCE, SEMANTIC] if args.strategy == "all" else [args.strategy]
    for strat in strategies:
        chunks = svc.chunk_articles(articles, strat, cfg)
        name = STRATEGY_FILES[strat]
        out = args.output_dir / f"{name}.jsonl"
        write_jsonl(chunks, out)
        write_provenance(chunks, args.output_dir / f"{name}.provenance.jsonl")
        print(f"  {strat}: {len(chunks)} chunks -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

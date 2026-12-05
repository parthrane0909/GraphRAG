"""Generate semantic embedding validation plot (cluster coloring; strategy comparison)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.services.embedding_service import embedding_service
from app.services.visualization_service import plot_embeddings


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> int:
    s = get_settings()
    out_dir = s.chunk_output_dir

    # semantic provenance has cluster ids
    prov = read_jsonl(out_dir / "semantic.provenance.jsonl") or read_jsonl(out_dir / "semantic.jsonl")
    texts = [p["text"] for p in prov]
    if not texts:
        print("no semantic chunks found; run chunker first", file=sys.stderr)
        return 2
    emb = embedding_service.encode(texts)
    labels = [str(p.get("cluster_id", p.get("strategy", "0"))) for p in prov]
    plot_embeddings(emb, labels, "Semantic chunks — UMAP projection (cluster-colored)",
                    out_dir / "embedding_projection.png")

    # strategy comparison
    multi_texts, multi_labels = [], []
    for strat, name in [("fixed_token", "fixed_token"), ("sentence", "sentence"), ("semantic", "semantic")]:
        rows = read_jsonl(out_dir / f"{name}.jsonl")
        for r in rows:
            multi_texts.append(r["text"])
            multi_labels.append(strat)
    if multi_texts:
        # sample per strategy for speed + balance
        import random
        rng = random.Random(42)
        sel = list(range(len(multi_texts)))
        if len(sel) > 6000:
            sel = rng.sample(sel, 6000)
        multi_texts = [multi_texts[i] for i in sel]; multi_labels = [multi_labels[i] for i in sel]
        multi_emb = embedding_service.encode(multi_texts)
        plot_embeddings(multi_emb, multi_labels, "Strategy comparison — UMAP projection",
                        out_dir / "strategy_comparison.png", max_points=6000)
    print("Wrote validation plots to", out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

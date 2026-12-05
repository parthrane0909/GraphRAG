"""build_graph.py — Phase 2: ingest articles + chunks + entities + relationships into Neo4j.

Requires chunk JSONL (with embeddings? No—embeddings are generated here if absent).
Input: processed articles jsonl + chunk jsonl (required fields). Embeds chunks, extracts entities.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.services.embedding_service import embedding_service  # noqa: E402
from app.services.entity_extraction_service import entity_extraction_service  # noqa: E402
from app.services.graph_service import GraphService  # noqa: E402


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(argv: list[str] | None = None) -> int:
    s = get_settings()
    p = argparse.ArgumentParser()
    p.add_argument("--articles", type=Path, default=s.data_dir / "processed" / "selected_abstracts.jsonl")
    p.add_argument("--chunks", type=Path, default=s.chunk_output_dir / f"{s.chunking_strategy}.jsonl"
                   if s.chunking_strategy != "fixed_token" else s.chunk_output_dir / "fixed_token.jsonl")
    p.add_argument("--chunks-name", default=None, help="fixed_token|sentence|semantic")
    p.add_argument("--batch-size", type=int, default=s.neo4j_batch_size)
    p.add_argument("--reset", action="store_true", help="destructive: clear graph first (explicit)")
    p.add_argument("--skip-similarity", action="store_true")
    args = p.parse_args(argv)

    if args.chunks_name:
        args.chunks = s.chunk_output_dir / f"{args.chunks_name}.jsonl"
    if not args.chunks.exists():
        print(f"chunks file not found: {args.chunks}", file=sys.stderr)
        return 2

    articles = read_jsonl(args.articles)
    chunks = read_jsonl(args.chunks)
    print(f"Articles={len(articles)} chunks={len(chunks)} from {args.chunks}")

    # generate embeddings (no recomputation cache loss); validate dim
    texts = [c["text"] for c in chunks]
    emb = embedding_service.encode(texts, batch_size=s.embedding_batch_size)
    for c, e in zip(chunks, emb):
        c["embedding"] = e.tolist()

    # entities per chunk
    mentions: list[dict] = []
    for c in chunks:
        for ent in entity_extraction_service.extract(c["text"], article_id=c["article_id"], chunk_id=c["chunk_id"]):
            mentions.append({"chunk_id": c["chunk_id"], "name": ent.name, "type": ent.type})
    print(f"Entity mentions={len(mentions)} (backend={entity_extraction_service.backend})")

    g = GraphService()
    if not g.repo.verify_connectivity():
        print("Neo4j unreachable", file=sys.stderr)
        return 3
    if args.reset:
        g.clear_graph()
    g.init_schema()
    g.ingest_articles(articles, batch_size=args.batch_size)
    g.ingest_chunks(chunks, batch_size=args.batch_size)
    g.ingest_mentions(mentions, batch_size=args.batch_size)
    if not args.skip_similarity:
        n = g.create_semantic_similarities(chunks, batch_size=args.batch_size)
        print(f"SEMANTIC_SIMILAR created={n}")

    stats = g.stats()
    emb_check = g.validate_embeddings()
    idx = g.vector_index_status()
    print("STATS", json.dumps(stats, indent=0))
    print("EMBEDDINGS", json.dumps(emb_check))
    print("VECTOR_INDEX", json.dumps(idx, indent=0))
    out = s.data_dir / "processed" / "graph_stats.json"
    out.write_text(json.dumps({"stats": stats, "embeddings": emb_check, "vector_index": idx}, indent=2), encoding="utf-8")
    g.repo.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

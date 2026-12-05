"""prepare_dataset.py — run dataset pipeline -> processed artifacts + audit."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.dataset_service import DatasetService  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--sample-size", type=int, default=None)
    p.add_argument("--seed", type=int, default=None)
    args = p.parse_args(argv)

    articles, matching, audit = DatasetService().prepare(sample_size=args.sample_size, seed=args.seed)
    print(f"Selected abstracts: {len(articles)}")
    print(f"Matching PubMedQA:  {len(matching)} (actual; not silently expanded)")
    print(f"Total source records: {audit.total_source_records}")
    print(f"Resolved dataset: {audit.resolved_scientific_dataset} (fallback={audit.scientific_fallback_used})")
    print(f"Missing article identifiers: {audit.missing_article_identifiers}")
    print(f"Missing metadata: {audit.missing_metadata}")
    print("Artifacts: data/processed/{dataset_config.json,dataset_audit.json,selected_abstracts.jsonl,matching_pubmedqa.jsonl}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

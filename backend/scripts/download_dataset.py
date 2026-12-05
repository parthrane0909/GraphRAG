"""download_dataset.py — fetch scientific_papers[pubmed] + pubmed_qa into HF cache."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.services.dataset_service import PUBMEDQA_ALIASES  # noqa: E402


def main() -> int:
    from datasets import load_dataset

    s = get_settings()
    print(f"Downloading {s.scientific_papers_dataset}[{s.scientific_papers_subset}] …")
    try:
        load_dataset(s.scientific_papers_dataset, s.scientific_papers_subset, split="train", streaming=True)
    except Exception as exc:  # noqa: BLE001
        print(f"  documented source unresolved ({exc}); mirror used at runtime")
    pq = PUBMEDQA_ALIASES.get(s.pubmedqa_dataset, s.pubmedqa_dataset)
    print(f"Downloading {pq}[{s.pubmedqa_subset}] …")
    load_dataset(pq, s.pubmedqa_subset, split="train")
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

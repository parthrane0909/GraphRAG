"""Streamlit bootstrap + path configuration. Reuses backend settings; never prints secrets."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = REPO_ROOT / "backend"

# Reuse existing backend package. No duplicated GraphRAG logic.
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Preserve reproducible backend env discovery without changing process-wide cwd.
# Existing Settings reads backend/.env + current .env; we do not read/print secrets here.


def backend_settings():
    from app.core.config import get_settings

    return get_settings()


def backend_path(value: str | os.PathLike[str], *, base: Path = BACKEND_ROOT) -> Path:
    """Resolve existing relative backend artifacts without requiring cwd=backend."""
    p = Path(value).expanduser()
    return p if p.is_absolute() else base / p


def processed_dir() -> Path:
    s = backend_settings()
    data_dir = backend_path(s.data_dir)
    return data_dir / "processed"


def chunk_output_dir() -> Path:
    s = backend_settings()
    return backend_path(s.chunk_output_dir)


def evaluation_output_dir() -> Path:
    s = backend_settings()
    return backend_path(s.eval_output_dir)


def dataset_processing_dir() -> Path:
    s = backend_settings()
    return backend_path(s.data_dir)


def read_json(path: Path, default=None):
    import json

    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def read_jsonl(path: Path, *, limit: int | None = None) -> list[dict]:
    import json

    if not path.exists():
        return []
    rows: list[dict] = []
    try:
        with path.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                value = json.loads(line)
                if isinstance(value, dict):
                    rows.append(value)
                if limit is not None and len(rows) >= limit:
                    break
    except (OSError, json.JSONDecodeError):
        return rows
    return rows

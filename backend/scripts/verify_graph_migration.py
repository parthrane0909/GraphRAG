#!/usr/bin/env python3
"""Read-only verification of a GraphRAG Neo4j migration.

Record a manifest from the existing local graph, upload the dump to Aura, then compare
the remote graph against the manifest. Never writes to the graph, never prints credentials.

Usage:
    python backend/scripts/verify_graph_migration.py --record /safe/backup/graph_manifest.json
    python backend/scripts/verify_graph_migration.py --expected /safe/backup/graph_manifest.json

Configuration comes from the existing Settings/environment (NEO4J_*), so remote checks use
the same secure secrets mechanism as the app. Exit code 1 means differences were found.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.repositories.neo4j_repository import Neo4jRepository
from app.services.graph_service import GraphService

COUNT_KEYS = ("articles", "chunks", "entities", "has_chunk", "mentions", "semantic_similar")
REQUIRED_GDS = (
    "gds.betweenness.stream",
    "gds.graph.drop",
    "gds.graph.project.cypher",
    "gds.pageRank.stream",
    "gds.util.asNode",
)


def collect_graph_manifest(repo: Neo4jRepository | None = None) -> dict[str, Any]:
    """Collect graph counts, embedding/index contract, constraints, and GDS availability."""
    created_repo = repo is None
    active_repo = repo or Neo4jRepository()
    try:
        service = GraphService(repo=active_repo)
        stats = service.stats()
        embeddings = service.validate_embeddings()
        vector = service.vector_index_status()
        indexes = active_repo.run(
            """
            SHOW INDEXES YIELD name, type, entityType, labelsOrTypes, properties, state, options
            RETURN name, type, entityType, labelsOrTypes, properties, state, options
            ORDER BY name
            """
        )
        constraints = active_repo.run(
            """
            SHOW CONSTRAINTS YIELD name, type, entityType, labelsOrTypes, properties
            RETURN name, type, entityType, labelsOrTypes, properties
            ORDER BY name
            """
        )
        gds_version = None
        gds_procedures: list[str] = []
        try:
            rows = active_repo.run("RETURN gds.version() AS version")
            gds_version = str((rows[0] if rows else {}).get("version") or "") or None
        except Exception:  # noqa: BLE001 - GDS is optional on AuraDB
            gds_version = None
        if gds_version:
            try:
                rows = active_repo.run(
                    "CALL gds.list() YIELD name WHERE name IN $required RETURN collect(name) AS available",
                    {"required": list(REQUIRED_GDS)},
                )
                gds_procedures = sorted((rows[0] if rows else {}).get("available") or [])
            except Exception:  # noqa: BLE001
                gds_procedures = []
        vector_entries = [_vector_contract(row) for row in indexes if str(row.get("type")) == "VECTOR"]
        return {
            "schema_version": 1,
            "recorded_utc": datetime.now(UTC).isoformat(),
            "counts": {key: stats.get(key) for key in COUNT_KEYS},
            "embeddings": {
                "chunks": embeddings.get("chunks"),
                "chunks_with_bad_or_missing_embedding": embeddings.get("chunks_with_bad_or_missing_embedding"),
                "embedding_dimension": embeddings.get("embedding_dimension"),
            },
            "vector_indexes": vector_entries,
            "vector_index_status": vector,
            "constraints": [
                {
                    "name": row.get("name"),
                    "type": row.get("type"),
                    "entityType": row.get("entityType"),
                    "labelsOrTypes": row.get("labelsOrTypes"),
                    "properties": row.get("properties"),
                }
                for row in constraints
            ],
            "gds": {"version": gds_version, "required_procedures_available": gds_procedures},
        }
    finally:
        if created_repo:
            active_repo.close()


def _vector_contract(row: dict[str, Any]) -> dict[str, Any]:
    raw_options = row.get("options")
    options: dict[str, Any] = raw_options if isinstance(raw_options, dict) else {}
    raw_config = options.get("indexConfig")
    index_config: dict[str, Any] = raw_config if isinstance(raw_config, dict) else {}
    return {
        "name": row.get("name"),
        "type": row.get("type"),
        "state": row.get("state"),
        "labelsOrTypes": row.get("labelsOrTypes"),
        "properties": row.get("properties"),
        "dimensions": index_config.get("vector.dimensions"),
        "similarity_function": str(index_config.get("vector.similarity_function") or "").lower() or None,
    }


def compare_manifests(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    """Return human-readable differences; GDS absence is reported but not a data-loss failure."""
    differences: list[str] = []
    expected_counts = expected.get("counts") or {}
    actual_counts = actual.get("counts") or {}
    for key in COUNT_KEYS:
        if expected_counts.get(key) != actual_counts.get(key):
            differences.append(f"count {key}: expected {expected_counts.get(key)!r}, found {actual_counts.get(key)!r}")

    expected_emb = expected.get("embeddings") or {}
    actual_emb = actual.get("embeddings") or {}
    for key in ("chunks", "chunks_with_bad_or_missing_embedding", "embedding_dimension"):
        if expected_emb.get(key) != actual_emb.get(key):
            differences.append(f"embedding {key}: expected {expected_emb.get(key)!r}, found {actual_emb.get(key)!r}")

    expected_vectors = {str(v.get("name")): v for v in expected.get("vector_indexes") or []}
    actual_vectors = {str(v.get("name")): v for v in actual.get("vector_indexes") or []}
    if set(expected_vectors) != set(actual_vectors):
        differences.append(f"vector indexes: expected {sorted(expected_vectors)}, found {sorted(actual_vectors)}")
    for name in sorted(set(expected_vectors) & set(actual_vectors)):
        for key in ("type", "state", "labelsOrTypes", "properties", "dimensions", "similarity_function"):
            if expected_vectors[name].get(key) != actual_vectors[name].get(key):
                differences.append(
                    f"vector index {name}.{key}: expected {expected_vectors[name].get(key)!r}, "
                    f"found {actual_vectors[name].get(key)!r}"
                )

    expected_constraints = {str(c.get("name")): c for c in expected.get("constraints") or []}
    actual_constraints = {str(c.get("name")): c for c in actual.get("constraints") or []}
    if set(expected_constraints) != set(actual_constraints):
        differences.append(
            f"constraints: expected {sorted(expected_constraints)}, found {sorted(actual_constraints)}"
        )
    return differences


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only GraphRAG Neo4j migration verification")
    parser.add_argument("--expected", type=Path, default=None, help="Previously recorded manifest to compare")
    parser.add_argument("--record", type=Path, default=None, help="Write the current safe manifest to this path")
    args = parser.parse_args(argv)

    manifest = collect_graph_manifest()
    if args.record:
        _write_json(args.record, manifest)
        print(f"Recorded safe graph manifest: {args.record}")
    if args.expected is None:
        print(json.dumps(manifest, indent=2, sort_keys=True))
        return 0

    expected = json.loads(args.expected.read_text(encoding="utf-8"))
    differences = compare_manifests(expected, manifest)
    result = {
        "matches": not differences,
        "differences": differences,
        "gds_version": (manifest.get("gds") or {}).get("version"),
        "gds_required_procedures_available": (manifest.get("gds") or {}).get("required_procedures_available"),
        "actual_counts": manifest.get("counts"),
        "actual_embeddings": manifest.get("embeddings"),
        "actual_vector_indexes": manifest.get("vector_indexes"),
        "actual_constraints": [c.get("name") for c in manifest.get("constraints") or []],
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not differences else 1


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

from scripts.verify_graph_migration import _vector_contract, compare_manifests


def manifest(**overrides):
    base = {
        "counts": {
            "articles": 5000,
            "chunks": 10635,
            "entities": 14736,
            "has_chunk": 10635,
            "mentions": 39882,
            "semantic_similar": 2779,
        },
        "embeddings": {"chunks": 10635, "chunks_with_bad_or_missing_embedding": 0, "embedding_dimension": 384},
        "vector_indexes": [
            {
                "name": "chunk_embedding_index",
                "type": "VECTOR",
                "state": "ONLINE",
                "labelsOrTypes": ["Chunk"],
                "properties": ["embedding"],
                "dimensions": 384,
                "similarity_function": "cosine",
            }
        ],
        "constraints": [{"name": "chunk_id_unique"}, {"name": "article_id_unique"}, {"name": "entity_key_unique"}],
    }
    base.update(overrides)
    return base


def test_identical_manifest_has_no_differences() -> None:
    assert compare_manifests(manifest(), manifest()) == []


def test_count_embedding_vector_and_constraint_differences_are_reported() -> None:
    actual = manifest()
    actual["counts"]["chunks"] = 10634
    actual["embeddings"]["embedding_dimension"] = 768
    actual["vector_indexes"][0]["similarity_function"] = "euclidean"
    actual["constraints"] = [{"name": "chunk_id_unique"}]
    differences = compare_manifests(manifest(), actual)
    assert any("count chunks" in d for d in differences)
    assert any("embedding_dimension" in d for d in differences)
    assert any("similarity_function" in d for d in differences)
    assert any("constraints" in d for d in differences)


def test_vector_contract_is_safe_and_normalizes_similarity() -> None:
    row = {
        "name": "chunk_embedding_index",
        "type": "VECTOR",
        "state": "ONLINE",
        "labelsOrTypes": ["Chunk"],
        "properties": ["embedding"],
        "options": {"indexConfig": {"vector.dimensions": 384, "vector.similarity_function": "COSINE"}},
    }
    contract = _vector_contract(row)
    assert contract["dimensions"] == 384
    assert contract["similarity_function"] == "cosine"
    assert "password" not in repr(contract).lower()

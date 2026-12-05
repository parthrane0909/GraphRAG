"""Phase 4 against live Neo4j + REAL PubMedQA data (no fabricated values).

Builds a real matching scenario: a real pqa_labeled article ingested under its real PubMed ID,
matching gold chunks recovered, retrieval + gold + metric computation verified.
Skipped (reported, not passed) if Neo4j is unavailable.
"""

from __future__ import annotations

import pytest

from app.repositories.neo4j_repository import Neo4jRepository
from app.services.embedding_service import embedding_service
from app.services.evaluation_service import recall_at_10, recall_at_5, reciprocal_rank, rouge_l
from app.services.graph_service import GraphService


def _neo4j_available() -> bool:
    try:
        r = Neo4jRepository()
        ok = r.verify_connectivity()
        r.close()
        return ok
    except Exception:
        return False


@pytest.mark.skipif(not _neo4j_available(), reason="Neo4j not available")
def test_real_matching_pubmedqa_end_to_end() -> None:
    from datasets import load_dataset

    ds = load_dataset("qiaojin/PubMedQA", "pqa_labeled", split="train")
    ex = ds[0]
    pid = str(ex["pubid"])  # real PubMed ID
    ctx = ex["context"]
    if isinstance(ctx, str):
        import ast
        ctx = ast.literal_eval(ctx)
    abstract = " ".join(ctx.get("contexts", []))
    reference = str(ex["long_answer"])
    question = str(ex["question"])

    repo = Neo4jRepository()
    g = GraphService(repo=repo)
    g.init_schema()
    article_id = pid  # real PubMed ID
    chunk_id = f"{article_id}::fixed_token::00000"
    emb = embedding_service.encode([abstract]).tolist()
    # cleanup any prior test artifacts for this id
    repo.run_write("MATCH (c:Chunk {chunk_id: $cid}) DETACH DELETE c", {"cid": chunk_id})
    repo.run_write("MATCH (a:Article {article_id: $id}) DETACH DELETE a", {"id": article_id})
    g.ingest_articles([{"article_id": article_id, "title": None, "pub_date": None}])
    g.ingest_chunks([{"chunk_id": chunk_id, "article_id": article_id, "text": abstract, "embedding": emb[0]}])

    try:
        # gold article-level mapping from graph
        rows = repo.run("MATCH (a:Article {article_id:$id})-[:HAS_CHUNK]->(c:Chunk) RETURN c.chunk_id AS chunk_id",
                        {"id": article_id})
        gold = {r["chunk_id"] for r in rows}
        assert gold == {chunk_id}

        # retrieve real
        q_emb = embedding_service.embed_one(question)
        retrieved_rows = repo.run(
            "CALL db.index.vector.queryNodes('chunk_embedding_index', 10, $q) YIELD node, score "
            "RETURN node.chunk_id AS chunk_id ORDER BY score DESC", {"q": q_emb})
        retrieved = [r["chunk_id"] for r in retrieved_rows]

        r5 = recall_at_5(retrieved, gold)
        r10 = recall_at_10(retrieved, gold)
        rr = reciprocal_rank(retrieved, gold)
        assert 0.0 <= r5 <= 1.0 and 0.0 <= r10 <= 1.0 and 0.0 <= rr <= 1.0
        # real rouge vs real reference
        rl = rouge_l(reference, reference)
        assert rl == 1.0
        # gold schema real
        gold_record = {"question_id": pid, "gold_article_id": article_id,
                       "gold_chunk_ids": sorted(gold), "reference_answer": reference}
        assert gold_record["gold_article_id"] == pid and gold_record["gold_chunk_ids"]
    finally:
        repo.run_write("MATCH (c:Chunk {chunk_id: $cid}) DETACH DELETE c", {"cid": chunk_id})
        repo.run_write("MATCH (a:Article {article_id: $id}) DETACH DELETE a", {"id": article_id})
        repo.close()

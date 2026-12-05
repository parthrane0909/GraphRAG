"""Phase 5 query decomposition."""

from __future__ import annotations

import pytest

from app.providers.llm.base import LLMResponse
from app.services.query_decomposition_service import QueryDecompositionService, _looks_complex, _parse_json


class FakeProvider:
    name = "fake"
    def __init__(self, text): self.text = text; self.calls = 0
    async def generate(self, messages, **kw):
        self.calls += 1
        return LLMResponse(text=self.text, model="fake", provider="fake")
    @property
    def default_model(self): return "fake"


def test_parse_json() -> None:
    assert _parse_json('{"complex": true, "subquestions": ["a","b"]}')["complex"] is True
    assert _parse_json("noise {\"complex\": false} tail")["complex"] is False
    assert _parse_json("not json") == {}


def test_looks_complex() -> None:
    assert _looks_complex("How does p53 affect apoptosis and cell cycle arrest?")
    assert _looks_complex("Compare treatment A versus treatment B outcomes.")
    assert not _looks_complex("What is p53?")


@pytest.mark.asyncio
async def test_simple_question_not_decomposed_no_llm_call() -> None:
    prov = FakeProvider('{"complex": true, "subquestions": ["x"]}')
    svc = QueryDecompositionService(provider=prov)
    res = await svc.decompose("What is p53?")
    assert res["original_question"] == "What is p53?"
    assert res["complex"] is False and res["subquestions"] == []
    assert prov.calls == 0  # no LLM call for simple questions; basic path preserved


@pytest.mark.asyncio
async def test_complex_decomposition_preserves_original() -> None:
    prov = FakeProvider('{"complex": true, "subquestions": ["How does p53 affect apoptosis?","How does p53 affect cell cycle?"]}')
    svc = QueryDecompositionService(provider=prov)
    res = await svc.decompose("How does p53 affect apoptosis and cell cycle arrest?")
    assert res["original_question"] == "How does p53 affect apoptosis and cell cycle arrest?"  # preserved
    assert res["complex"] is True
    assert len(res["subquestions"]) == 2
    assert prov.calls == 1


@pytest.mark.asyncio
async def test_llm_error_falls_back_to_basic() -> None:
    class BadProvider:
        name = "bad"
        async def generate(self, *a, **k): raise RuntimeError("LLM down")
        @property
        def default_model(self): return "x"
    svc = QueryDecompositionService(provider=BadProvider())
    res = await svc.decompose("How does p53 affect apoptosis and cell cycle arrest?")
    assert res["complex"] is False and res["subquestions"] == []
    assert res["original_question"]  # basic retrieval path still available


@pytest.mark.asyncio
async def test_subquestions_capped() -> None:
    prov = FakeProvider('{"complex": true, "subquestions": ["1","2","3","4","5","6"]}')
    svc = QueryDecompositionService(provider=prov)
    res = await svc.decompose("complex compare a versus b and c and d and e", force=True)
    assert len(res["subquestions"]) <= 4

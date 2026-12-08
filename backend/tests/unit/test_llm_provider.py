"""LLM provider abstraction + grounded prompt + citations + error handling."""

from __future__ import annotations

import pytest

from app.core.exceptions import LLMProviderError
from app.models.retrieval import RetrievedChunk
from app.providers.llm.base import LLMMessage, LLMProvider
from app.providers.llm.local_provider import LocalProvider
from app.providers.llm.openai_provider import OpenAIProvider
from app.services.llm_service import build_evidence_prompt, extract_citations, get_llm_provider


def test_provider_factory() -> None:
    assert isinstance(get_llm_provider("local"), LocalProvider)
    assert isinstance(get_llm_provider("ollama"), LocalProvider)
    assert isinstance(get_llm_provider("tgi"), LocalProvider)
    assert isinstance(get_llm_provider("openai"), OpenAIProvider)
    with pytest.raises(LLMProviderError):
        get_llm_provider("nope")


def test_openai_requires_key(monkeypatch) -> None:
    from app.core.config import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "openai_api_key", "", raising=False)
    p = OpenAIProvider()
    with pytest.raises(LLMProviderError):
        p._client()


def test_local_provider_no_key_needed() -> None:
    p = LocalProvider()
    c = p._client()
    assert c is not None
    assert p.default_model  # configured local model


def test_llmprovider_is_abc() -> None:
    assert LLMProvider.__abstractmethods__ >= {"generate"}
    msg = LLMMessage(role="user", content="hi")
    assert msg.role == "user"


def _chunks() -> list[RetrievedChunk]:
    return [RetrievedChunk(chunk_id="c1", article_id="A1", text="p53 is a tumor suppressor.",
                           similarity_score=0.8, graph_relevance=1.0, score=0.83)]


def test_evidence_prompt_grounding_and_traceability() -> None:
    prompt = build_evidence_prompt("What is p53?", _chunks())
    assert "What is p53?" in prompt
    assert "article_id=A1" in prompt and "chunk_id=c1" in prompt
    assert "p53 is a tumor suppressor" in prompt
    assert "only the evidence" in prompt.lower()


def test_evidence_prompt_empty() -> None:
    prompt = build_evidence_prompt("q?", [])
    assert "no evidence retrieved" in prompt


def test_citations_traceability() -> None:
    answer = "p53 is a tumor suppressor [A1::c1]."
    cites = extract_citations(answer, _chunks())
    assert len(cites) == 1 and cites[0].article_id == "A1" and cites[0].chunk_id == "c1"


def test_citation_verification_removes_unsupported_and_keeps_real() -> None:
    from app.services.llm_service import sanitize_citations

    answer = "Supported [A1::c1]. Unsupported [FAKE::nope]. Legacy [c1]. Number [1]."
    cleaned = sanitize_citations(answer, _chunks())
    assert "[A1::c1]" in cleaned
    assert "[FAKE::nope]" not in cleaned
    assert "[c1]" not in cleaned  # chunk-only shorthand is normalized or rejected
    assert "[A1::c1]" in cleaned  # valid [1] mapped to verified source
    assert "[1]" not in cleaned

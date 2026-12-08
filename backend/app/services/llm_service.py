"""LLM provider factory + grounded generation."""

from __future__ import annotations

import re

from app.core.config import get_settings
from app.core.exceptions import LLMProviderError
from app.models.generation import AnswerCitation
from app.models.retrieval import RetrievedChunk
from app.providers.llm.base import LLMProvider
from app.providers.llm.local_provider import LocalProvider
from app.providers.llm.openai_provider import OpenAIProvider

SYSTEM_PROMPT = (
    "You are a careful scientific research assistant answering questions over PubMed abstracts.\n"
    "RULES:\n"
    "1. Use ONLY the retrieved scientific evidence provided. Do NOT fabricate scientific claims.\n"
    "2. Distinguish EVIDENCE (what the cited chunks state) from INFERENCE (your reasoning).\n"
    "3. If the evidence is insufficient to answer, say so explicitly.\n"
    "4. Cite supporting sources as [article_id::chunk_id].\n"
    "5. Be concise and precise; do not overstate. Answer in plain language."
)

EVIDENCE_TEMPLATE = """Question:
{question}

Retrieved scientific evidence (each item has article_id + chunk_id):
{evidence}

Instructions: Answer using only the evidence above. Cite [article_id::chunk_id]. \
Separate 'Evidence' from 'Inference'. If insufficient, state that."""


def get_llm_provider(provider: str | None = None) -> LLMProvider:
    name = (provider or get_settings().llm_provider).lower()
    if name == "openai":
        return OpenAIProvider()
    if name in ("local", "ollama", "tgi"):
        return LocalProvider()
    raise LLMProviderError(f"Unknown LLM provider: {name!r} (expected 'openai' or 'local')")


def build_evidence_prompt(question: str, chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        evidence = "(no evidence retrieved)"
    else:
        lines = []
        for i, c in enumerate(chunks, 1):
            lines.append(
                f"[{i}] article_id={c.article_id} chunk_id={c.chunk_id} "
                f"(score={c.score:.3f}, vector={c.similarity_score:.3f}, graph={c.graph_relevance:.3f})\n"
                f"    {c.text.strip()}"
            )
        evidence = "\n".join(lines)
    return EVIDENCE_TEMPLATE.format(question=question.strip(), evidence=evidence)


CITATION_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")


def sanitize_citations(answer: str, chunks: list[RetrievedChunk]) -> str:
    """Remove explicit article_id::chunk_id citations that are not in retrieved evidence."""
    valid_keys = {f"{c.article_id}::{c.chunk_id}" for c in chunks}
    chunk_to_full = {c.chunk_id: f"[{c.article_id}::{c.chunk_id}]" for c in chunks}

    def _check(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if inner in valid_keys:
            return match.group(0)
        if inner in chunk_to_full:
            return chunk_to_full[inner]
        if "::" not in inner:
            return match.group(0)
        return ""

    cleaned = CITATION_BRACKET_RE.sub(_check, answer)
    # Models sometimes cite the numbered evidence list; map valid [n] to verified source citations.
    numeric_re = re.compile(r"\[(\d+)\]")

    def _check_number(match: re.Match[str]) -> str:
        n = int(match.group(1))
        if 1 <= n <= len(chunks):
            c = chunks[n - 1]
            return f"[{c.article_id}::{c.chunk_id}]"
        return ""

    cleaned = numeric_re.sub(_check_number, cleaned)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def extract_citations(answer: str, chunks: list[RetrievedChunk]) -> list[AnswerCitation]:
    """Return verified citations actually referenced in answer; evidence itself remains attached."""
    cited: list[AnswerCitation] = []
    seen: set[str] = set()
    for c in chunks:
        token = f"[{c.article_id}::{c.chunk_id}]"
        key = f"{c.article_id}::{c.chunk_id}"
        referenced = token in answer or c.chunk_id in answer
        if referenced and key not in seen:
            seen.add(key)
            cited.append(AnswerCitation(article_id=c.article_id, chunk_id=c.chunk_id,
                                        quote=c.text.strip()[:300], score=c.score))
    return cited

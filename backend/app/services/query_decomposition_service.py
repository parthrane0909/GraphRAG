"""Phase 5: query decomposition for multi-hop questions via a lightweight LLM."""

from __future__ import annotations

import json
import re

from app.core.config import get_settings
from app.core.logging import get_logger
from app.providers.llm.base import LLMMessage
from app.services.latency import measure
from app.services.llm_service import get_llm_provider

logger = get_logger(__name__)

DECOMPOSITION_SYSTEM = (
    "You break complex scientific questions into relevant subquestions for retrieval.\n"
    "Output ONLY a JSON object: {\"complex\": true|false, \"subquestions\": [\"...\"]}.\n"
    "- Keep the original question's intent; subquestions must be relevant to answering it.\n"
    "- For simple single-fact questions, return {\"complex\": false, \"subquestions\": []}.\n"
    "- At most 4 subquestions. No prose outside JSON."
)

# cheap heuristic to avoid an LLM call for clearly-simple questions
_COMPLEX_HINTS = re.compile(
    r"\b(and|or|compare|comparison|versus|vs|relationship between|effect of|impact of|how does.*affect|"
    r"difference between|both|multi|mechanism.*and|role.*and|what.*and why|interaction)\b",
    re.IGNORECASE,
)


class QueryDecompositionService:
    def __init__(self, provider=None) -> None:
        self._provider = provider
        self._settings = get_settings()

    @property
    def provider(self):
        if self._provider is None:
            self._provider = get_llm_provider()
        return self._provider

    async def decompose(self, question: str, *, force: bool | None = None) -> dict:
        """Return {original_question, complex, subquestions}. Never drops original question.

        Simple questions -> not complex, empty subquestions. Falls back safely on LLM error.
        """
        question = question.strip()
        result = {"original_question": question, "complex": False, "subquestions": []}
        if not question:
            return result

        if force is None and not _looks_complex(question):
            return result  # don't call LLM for simple questions; basic path preserved

        try:
            model = self._settings.effective_decomposition_model()
            with measure("llm_generation_decomposition"):
                resp = await self.provider.generate(
                    [LLMMessage(role="system", content=DECOMPOSITION_SYSTEM),
                     LLMMessage(role="user", content=question)],
                    model=model, temperature=0.0, max_tokens=512,
                )
            parsed = _parse_json(resp.text)
            subs = [str(s).strip() for s in parsed.get("subquestions", []) if str(s).strip()]
            subs = subs[:4]
            complex_flag = bool(parsed.get("complex", bool(subs))) or force is True
            result["complex"] = complex_flag and len(subs) > 0
            result["subquestions"] = subs if result["complex"] else []
        except Exception as exc:  # noqa: BLE001 - decomposition must not break basic retrieval
            logger.warning("Query decomposition failed (%s); falling back to basic retrieval", exc)
            result = {"original_question": question, "complex": False, "subquestions": []}
        return result


def _looks_complex(question: str) -> bool:
    if len(question) > 200:
        return True
    if question.count("?") > 1:
        return True
    return bool(_COMPLEX_HINTS.search(question))


def _parse_json(text: str) -> dict:
    text = text.strip()
    # extract first {...} block
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return {}
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else {}
    except json.JSONDecodeError:
        return {}


query_decomposition_service = QueryDecompositionService()

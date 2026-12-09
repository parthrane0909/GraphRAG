"""OpenAI API provider. Credentials from env (OPENAI_API_KEY); never hard-coded."""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.core.exceptions import LLMProviderError
from app.providers.llm.base import LLMMessage, LLMProvider, LLMResponse


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self) -> None:
        self._settings = get_settings()
        self._async_client: Any = None  # reuse connection pool; constructed lazily

    @property
    def default_model(self) -> str:
        return self._settings.openai_model or self._settings.llm_model

    def _client(self):
        try:
            from openai import AsyncOpenAI
        except ImportError as exc:  # pragma: no cover
            raise LLMProviderError("openai package not installed", detail=str(exc)) from exc
        api_key = self._settings.openai_api_key
        if not api_key:
            raise LLMProviderError("OPENAI_API_KEY is not set (required for LLM_PROVIDER=openai)")
        if self._async_client is None:
            self._async_client = AsyncOpenAI(
                api_key=api_key,
                base_url=self._settings.openai_base_url,
                timeout=self._settings.llm_timeout_seconds,
            )
        return self._async_client

    async def generate(
        self,
        messages: list[LLMMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        s = self._settings
        client = self._client()
        try:
            resp = await client.chat.completions.create(
                model=model or self.default_model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=s.llm_temperature if temperature is None else temperature,
                max_tokens=s.llm_max_tokens if max_tokens is None else max_tokens,
            )
        except Exception as exc:
            raise LLMProviderError("OpenAI request failed", detail=_safe(exc)) from exc
        choice = resp.choices[0]
        usage = getattr(resp, "usage", None)
        return LLMResponse(
            text=(choice.message.content or "").strip(),
            model=resp.model or (model or self.default_model),
            provider=self.name,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            finish_reason=choice.finish_reason,
        )


def _safe(exc: Exception) -> str:
    # avoid leaking keys in error detail
    msg = str(exc)
    return msg.replace(get_settings().openai_api_key or "\0", "***") if get_settings().openai_api_key else msg

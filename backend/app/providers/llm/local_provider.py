"""Local inference provider — OpenAI-compatible server (Ollama or TGI). No credentials needed."""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.core.exceptions import LLMProviderError
from app.providers.llm.base import LLMMessage, LLMProvider, LLMResponse


class LocalProvider(LLMProvider):
    """Targets a local OpenAI-compatible endpoint.

    Ollama:  http://localhost:11434/v1   (model e.g. qwen2.5:0.5b)
    TGI:     http://localhost:8080/v1    (any served model)
    """

    name = "local"

    def __init__(self) -> None:
        self._settings = get_settings()
        self._async_client: Any = None  # reuse connection pool; constructed lazily

    @property
    def default_model(self) -> str:
        return self._settings.local_llm_model or self._settings.llm_model

    def _client(self):
        try:
            from openai import AsyncOpenAI
        except ImportError as exc:  # pragma: no cover
            raise LLMProviderError("openai package not installed", detail=str(exc)) from exc
        s = self._settings
        if self._async_client is None:
            self._async_client = AsyncOpenAI(
                api_key=s.local_llm_api_key or "not-needed",   # local servers ignore it
                base_url=s.local_llm_base_url,
                timeout=s.llm_timeout_seconds,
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
            raise LLMProviderError(
                f"Local LLM request failed (base_url={s.local_llm_base_url}); is Ollama/TGI running?",
                detail=str(exc),
            ) from exc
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

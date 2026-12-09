"""Per-request monotonic latency instrumentation; no secrets or generated content recorded."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from typing import Any

PHASES = (
    "resource_init",
    "embedding_init",
    "query_embedding",
    "vector_search",
    "graph_expansion",
    "query_decomposition",
    "centrality_reranking",
    "evidence_construction",
    "llm_generation",
    "citation_verification",
    "total_request",
)

SKIPPED_PHASES = tuple(p for p in PHASES if p != "total_request")


@dataclass
class RequestTiming:
    """Accumulates seconds per phase. Nested retrieval calls are summed per request."""

    phase_timings: dict[str, float] = field(default_factory=lambda: {p: 0.0 for p in PHASES})
    counts: dict[str, int] = field(default_factory=dict)
    details: dict[str, Any] = field(default_factory=dict)

    def add(self, phase: str, seconds: float) -> None:
        if seconds < 0:  # defensive; monotonic should never regress
            return
        self.phase_timings[phase] = self.phase_timings.get(phase, 0.0) + float(seconds)
        self.counts[phase] = self.counts.get(phase, 0) + 1

    def snapshot(self, *, total_request: float | None = None) -> dict[str, Any]:
        timings = {p: round(self.phase_timings.get(p, 0.0), 6) for p in PHASES}
        for extra, seconds in self.phase_timings.items():
            if extra not in timings:
                timings[extra] = round(seconds, 6)
        if total_request is not None:
            timings["total_request"] = round(float(total_request), 6)
        return {
            "schema_version": 1,
            "clock": "monotonic",
            "unit": "seconds",
            "phases": list(PHASES),
            "phase_timings": timings,
            # concise alias for UI consumers
            "timing": timings,
            "counts": dict(sorted(self.counts.items())),
            "details": _safe_details(self.details),
        }


_active_timing: ContextVar[RequestTiming | None] = ContextVar("graphrag_request_timing", default=None)


def current_timing() -> RequestTiming | None:
    return _active_timing.get()


def start_request() -> tuple[RequestTiming, Token[RequestTiming | None]]:
    timing = RequestTiming()
    return timing, _active_timing.set(timing)


def stop_request(token: Token[RequestTiming | None]) -> None:
    _active_timing.reset(token)


def add(phase: str, seconds: float) -> None:
    timing = current_timing()
    if timing is not None:
        timing.add(phase, seconds)


def add_detail(key: str, value: Any) -> None:
    timing = current_timing()
    if timing is None:
        return
    if key in {"prompt", "answer", "question", "api_key", "password", "secret"}:
        return
    timing.details[key] = _safe_value(value)


@contextmanager
def measure(phase: str) -> Iterator[None]:
    """Measure a phase with `time.monotonic`, accumulating when a request tracker exists."""
    started = time.monotonic()
    try:
        yield
    finally:
        add(phase, time.monotonic() - started)


def _safe_value(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        if isinstance(value, str):
            return value[:200]
        return value
    if isinstance(value, list):
        return [_safe_value(v) for v in value[:20]]
    if isinstance(value, dict):
        return _safe_details(value)
    return value.__class__.__name__


def _safe_details(value: dict[str, Any]) -> dict[str, Any]:
    blocked = {"prompt", "answer", "question", "api_key", "password", "secret", "credentials", "token"}
    return {str(k): _safe_value(v) for k, v in value.items() if str(k).lower() not in blocked}

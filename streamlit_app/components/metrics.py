"""Metric rendering with explicit unavailable state; never invent zeros."""

from __future__ import annotations

import math
from typing import Any

import streamlit as st


def metric_value(value: Any, *, percent: bool = False) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return "Unavailable"
        return f"{value * 100:.2f}%" if percent else f"{value:.4f}"
    return str(value)


def render_metric(label: str, value: Any, *, help_text: str | None = None) -> None:
    st.metric(label, metric_value(value), help=help_text)


def render_available_metrics(aggregate: dict[str, Any], *, n: int = 0) -> None:
    keys = [
        ("Recall@5", "Fraction of relevant article/chunk evidence found in top 5."),
        ("Recall@10", "Fraction of relevant article/chunk evidence found in top 10."),
        ("MRR", "Mean reciprocal rank of the first relevant result."),
        ("ROUGE-L", "Longest-common-subsequence overlap between generated and reference answers."),
        ("BERTScore", "Semantic similarity between generated and reference answers; null/unavailable when not computed."),
    ]
    cols = st.columns(len(keys))
    for col, (key, help_text) in zip(cols, keys):
        value = aggregate.get(key) if aggregate else None
        with col:
            render_metric(key, value, help_text=help_text + " Unavailable unless a real evaluation artifact contains it.")
    st.caption(
        f"n = {n if n else aggregate.get('n', 0) if aggregate else 0} matching questions · {aggregate.get('aggregation', 'no aggregation reported') if aggregate else 'no evaluation artifact'}"
    )


def render_json_unavailable(label: str, value: Any, message: str) -> None:
    if value:
        st.json(value)
    else:
        st.info(message)

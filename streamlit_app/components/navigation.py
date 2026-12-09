"""Consistent page navigation + shared presentation helpers."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import streamlit as st


@contextmanager
def card(*, border: bool = True) -> Iterator[st.delta_generator.DeltaGenerator]:
    """Consistent layered scientific panel; safe inside/outside forms only where Streamlit permits."""
    container = st.container(border=border)
    with container:
        yield container


def page_header(title: str, subtitle: str, *, eyebrow: str | None = None) -> None:
    st.markdown('<div class="graphrag-reveal"></div>', unsafe_allow_html=True)
    if eyebrow:
        st.caption(eyebrow.upper())
    st.title(title)
    st.markdown(f'<p class="page-subtitle">{subtitle}</p>', unsafe_allow_html=True)


def section_header(title: str, description: str | None = None, *, eyebrow: str | None = None) -> None:
    st.markdown('<div class="graphrag-section-space"></div>', unsafe_allow_html=True)
    if eyebrow:
        st.caption(eyebrow.upper())
    st.markdown(f'<h3 class="graphrag-section-title">{title}</h3>', unsafe_allow_html=True)
    if description:
        st.markdown(f'<p class="graphrag-section-subtitle">{description}</p>', unsafe_allow_html=True)


def status_badge(label: str, status: str = "neutral") -> None:
    safe_status = status.replace(" ", "-")
    st.markdown(
        f'<span class="graphrag-badge graphrag-badge-{safe_status}">{label}</span>',
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: object, *, help_text: str | None = None) -> None:
    rendered = value if value is None or isinstance(value, (str, int, float)) else str(value)
    st.metric(label, rendered if rendered is not None else "Unavailable", help=help_text)


def inject_global_styles() -> None:
    from streamlit_app.config import REPO_ROOT

    style_path = REPO_ROOT / "streamlit_app" / "styles" / "theme.css"
    css = style_path.read_text(encoding="utf-8") if style_path.exists() else ""
    prefix = _font_face_css(REPO_ROOT / "frontend" / "public" / "fonts" / "Aspekta.woff2")
    if css or prefix:
        st.markdown(f"<style>{prefix}{css}</style>", unsafe_allow_html=True)


def _font_face_css(font_path) -> str:
    """Inline retained original font; font problems silently fall back to system type."""
    try:
        import base64

        encoded = base64.b64encode(font_path.read_bytes()).decode("ascii")
    except OSError:
        return ""
    return (
        "@font-face { font-family:'Aspekta'; font-style:normal; font-weight:100 900; "
        f"font-display:swap; src:url('data:font/woff2;base64,{encoded}') format('woff2'); }}\n"
    )


def empty_state(title: str, message: str) -> None:
    st.info(f"**{title}**\n\n{message}")


def error_state(title: str, message: str, *, retry_key: str | None = None) -> None:
    st.error(f"**{title}**\n\n{message}")
    if retry_key:
        st.button("Retry", key=retry_key, on_click=lambda: st.rerun())

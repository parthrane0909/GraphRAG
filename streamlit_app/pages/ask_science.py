"""Ask Science — unchanged GraphRAG pipeline + verified evidence/citation rendering."""

from __future__ import annotations

import streamlit as st
from streamlit.components.v1 import html

from app.core.logging import sanitize
from streamlit_app.components.answer_display import render_answer
from streamlit_app.components.navigation import page_header
from streamlit_app.services.graphrag_service import answer_question

SUGGESTIONS = [
    "What is the role of p53 in cancer?",
    "How does DNA damage activate p53?",
    "Compare apoptosis induction by p53 versus MDM2 inhibition.",
    "What is the relationship between CDKN2A and RB?",
]
MAX_QUESTION_LENGTH = 8000


def render() -> None:
    page_header(
        "Ask Scientific Literature",
        "Explore scientific evidence, discover relationships, and generate source-grounded answers from the research knowledge graph.",
        eyebrow="Scientific research assistant",
    )

    st.session_state.setdefault("scientific_question", SUGGESTIONS[0])
    st.session_state.setdefault("ask_result", None)
    st.session_state.setdefault("ask_error", None)
    st.session_state.setdefault("ask_in_progress", False)
    st.session_state.setdefault("recent_queries", [])

    st.markdown("**Try a scientific question**")
    suggestion_cols = st.columns(2)
    for i, suggestion in enumerate(SUGGESTIONS):
        suggestion_cols[i % 2].button(
            suggestion,
            key=f"suggestion_{i}",
            width="stretch",
            disabled=st.session_state["ask_in_progress"],
            on_click=_use_suggestion,
            args=(suggestion,),
        )

    submitted = False
    with st.form("ask_science_form", clear_on_submit=False, border=True):
        st.text_area(
            "Your scientific question",
            key="scientific_question",
            placeholder="e.g. How does p53 regulate DNA damage response, and what happens when TP53 is mutated?",
            height=150,
            max_chars=MAX_QUESTION_LENGTH,
            disabled=st.session_state["ask_in_progress"],
            help="Press Enter to submit · Shift+Enter for a new line. Retrieval + generation run only on submission.",
        )
        with st.expander("Advanced retrieval options", expanded=False):
            st.number_input(
                "Number of evidence passages",
                min_value=1,
                max_value=50,
                value=5,
                step=1,
                key="ask_top_k",
                help="Advanced setting: top_k. Number of evidence chunks passed through existing retrieval + reranking.",
            )
            st.checkbox(
                "Explore related scientific concepts", value=True, key="ask_expand_graph", help="Advanced setting: expand_graph. Include depth-two shared-entity evidence."
            )
            st.checkbox(
                "Break complex questions into smaller parts",
                value=False,
                key="ask_decompose",
                help="Advanced setting: decompose. Split complex multi-hop questions into subquestions.",
            )
            st.checkbox(
                "Improve evidence ranking using graph relationships",
                value=False,
                key="ask_graph_rerank",
                help="Advanced setting: graph_rerank. Blend retrieval score with normalized Neo4j GDS centrality.",
            )
        # Streamlit text areas natively use Ctrl+Enter; add exact Enter/Shift+Enter parity without a new component.
        html(
            """
            <script>
            (() => {
              const doc = window.parent.document;
              if (doc.__graphragEnterBound) return;
              doc.__graphragEnterBound = true;
              doc.addEventListener('keydown', (event) => {
                if (event.key !== 'Enter' || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return;
                const target = event.target;
                if (!target || target.tagName !== 'TEXTAREA') return;
                if ((target.getAttribute('aria-label') || '') !== 'Your scientific question') return;
                event.preventDefault();
                const submit = doc.querySelector('.stFormSubmitButton button, button[data-testid="stFormSubmitButton"], button[kind="primaryFormSubmit"]');
                if (submit && !submit.disabled) submit.click();
              });
            })();
            </script>
            """,
            height=0,
            width=0,
        )
        submitted = st.form_submit_button(
            "Generate Answer",
            type="primary",
            disabled=st.session_state["ask_in_progress"],
            width="stretch",
        )

    if submitted:
        _submit()

    col1, col2 = st.columns([1, 1])
    if col1.button(
        "Retry last question",
        key="ask_retry",
        disabled=st.session_state["ask_in_progress"] or not st.session_state.get("last_question"),
    ):
        _submit(question=st.session_state["last_question"])
    if col2.button("Ask another question", key="ask_reset", disabled=st.session_state["ask_in_progress"]):
        st.session_state["scientific_question"] = ""
        st.session_state["ask_result"] = None
        st.session_state["ask_error"] = None
        st.session_state["last_question"] = ""
        st.rerun()

    if st.session_state.get("ask_error"):
        st.error(f"**Unable to complete your question.**\n\n{st.session_state['ask_error']}")
    elif st.session_state.get("ask_result") is not None:
        render_answer(st.session_state["ask_result"])
    elif not st.session_state["ask_in_progress"]:
        st.info(
            "**No answer yet**\n\nSubmit a scientific question to see a source-grounded answer, retrieved evidence, scores, citations, and graph context."
        )


def _use_suggestion(suggestion: str) -> None:
    st.session_state["scientific_question"] = suggestion
    st.session_state["ask_error"] = None


def _submit(question: str | None = None) -> None:
    if st.session_state.get("ask_in_progress"):
        return
    trimmed = (question if question is not None else st.session_state.get("scientific_question", "")).strip()
    if not trimmed:
        st.session_state["ask_error"] = "Enter a scientific question before submitting."
        return
    if len(trimmed) > MAX_QUESTION_LENGTH:
        st.session_state["ask_error"] = "Question is too long. Keep it under 8,000 characters."
        return

    try:
        top_k = int(st.session_state.get("ask_top_k", 5))
    except (TypeError, ValueError):
        st.session_state["ask_error"] = "Top K must be a whole number between 1 and 50."
        return
    if not 1 <= top_k <= 50:
        st.session_state["ask_error"] = "Top K must be between 1 and 50."
        return

    st.session_state["ask_in_progress"] = True
    st.session_state["ask_error"] = None
    st.session_state["last_question"] = trimmed
    try:
        with st.spinner("Embedding query → vector retrieval → graph expansion → reranking → grounded generation…"):
            result = answer_question(
                trimmed,
                top_k=top_k,
                expand_graph=bool(st.session_state.get("ask_expand_graph", True)),
                decompose=bool(st.session_state.get("ask_decompose", False)),
                graph_rerank=bool(st.session_state.get("ask_graph_rerank", False)),
            )
        st.session_state["ask_result"] = result
        recent = st.session_state.get("recent_queries", [])
        st.session_state["recent_queries"] = [trimmed, *[q for q in recent if q != trimmed]][:8]
    except Exception as exc:  # noqa: BLE001 - render actionable safe error, never fabricate
        st.session_state["ask_result"] = None
        st.session_state["ask_error"] = _safe_error(exc)
    finally:
        st.session_state["ask_in_progress"] = False


def _safe_error(exc: Exception) -> str:
    """No raw provider secrets/environment; concise error + service hints."""
    name = exc.__class__.__name__
    code = getattr(exc, "code", None)
    message = sanitize(str(exc).strip()) or name
    if code == "NEO4J_UNAVAILABLE" or name == "Neo4jUnavailableError":
        category = str(getattr(exc, "error_category", "") or "unknown")
        if category == "authentication":
            return "Neo4j authentication failed. Check NEO4J_USER and NEO4J_PASSWORD secrets; no credentials were shown."
        if category == "network":
            return (
                "Neo4j is unreachable. Check NEO4J_URI, TLS scheme, instance status, firewall/IP allowlist; "
                "localhost cannot be used from Community Cloud."
            )
        if category == "configuration":
            return "Neo4j configuration is invalid. Check the URI scheme/format and database name; no credentials were shown."
        if category == "database":
            return "Neo4j database selection failed. Check NEO4J_DATABASE and user permissions; no graph data was changed."
        if category == "timeout":
            return "Neo4j request timed out. Check Aura status, network, and instance resources; no synthetic evidence was returned."
        if category == "transient":
            return "Neo4j transient failure. Retry later; vector results are preserved when retrieval returns them."
        return "Neo4j retrieval failed. Check Neo4j connection + index; no synthetic evidence was returned."
    if code == "LLM_PROVIDER_ERROR" or name == "LLMProviderError":
        return "The configured LLM provider failed. Check Ollama/TGI/OpenAI + model availability; no fabricated answer was returned."
    if code == "EMBEDDING_ERROR" or name == "EmbeddingError":
        return "Embedding generation failed. Check embedding model + CPU/GPU; no answer was generated."
    if code == "GRAPH_EXPANSION_ERROR":
        return "Graph expansion failed; available vector results are preserved when returned. Check Neo4j."
    return f"{name}: {sanitize(message)[:500]}"

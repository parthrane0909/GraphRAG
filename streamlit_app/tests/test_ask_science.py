from __future__ import annotations

from streamlit.testing.v1 import AppTest

from app.models.generation import AnswerCitation, GenerationResponse
from app.models.retrieval import GraphExpansionStatus, RetrievalResponse, RetrievedChunk
from streamlit_app.pages import ask_science


def ask_app() -> AppTest:
    at = AppTest.from_function(_ask_science_page)
    at.run(timeout=30)
    return at


def _ask_science_page() -> None:
    from streamlit_app.pages.ask_science import render

    render()


def retrieval() -> RetrievalResponse:
    c = RetrievedChunk(
        chunk_id="c1",
        article_id="A1",
        text="p53 is a tumor suppressor.",
        article_title=None,
        similarity_score=0.8,
        graph_relevance=1.0,
        graph_distance=0,
        score=0.86,
        source="vector",
    )
    return RetrievalResponse(
        query="What is p53?",
        top_k=5,
        expand_graph=True,
        alpha=0.7,
        beta=0.3,
        initial_vector_results=[c],
        graph_expanded_results=[],
        final_ranked_chunks=[c],
        source_article_ids=["A1"],
        chunk_ids=["c1"],
        graph_expansion_status=GraphExpansionStatus.SUCCESS,
    )


def result() -> GenerationResponse:
    return GenerationResponse(
        question="What is p53?",
        answer="p53 is a tumor suppressor [A1::c1].",
        citations=[AnswerCitation(article_id="A1", chunk_id="c1", quote="p53 is a tumor suppressor.", score=0.86)],
        source_article_ids=["A1"],
        chunk_ids=["c1"],
        evidence_count=1,
        insufficient_evidence=False,
        model="qwen2.5:0.5b",
        provider="local",
        graph_expansion_status=GraphExpansionStatus.SUCCESS,
        retrieval=retrieval(),
    )


def test_ask_rendering_and_clear_composer() -> None:
    at = ask_app()
    assert not at.exception
    labels = [x.label for x in at.text_area]
    assert "Your scientific question" in labels
    button_labels = [x.label for x in at.button]
    assert "Generate Answer" in button_labels
    assert "Number of evidence passages" in [x.label for x in at.number_input]
    assert "Explore related scientific concepts" in [x.label for x in at.checkbox]
    assert "Break complex questions into smaller parts" in [x.label for x in at.checkbox]
    assert "Improve evidence ranking using graph relationships" in [x.label for x in at.checkbox]


def test_question_submission_answer_evidence_citation_and_options(monkeypatch) -> None:
    calls = {}

    def fake_answer(question, **kwargs):
        calls["question"] = question
        calls.update(kwargs)
        return result()

    monkeypatch.setattr(ask_science, "answer_question", fake_answer)
    at = ask_app()
    assert not at.exception
    at.text_area(key="scientific_question").set_value("What is p53?")
    at.number_input(key="ask_top_k").set_value(8)
    at.checkbox(key="ask_expand_graph").set_value(False)
    at.checkbox(key="ask_decompose").set_value(True)
    at.checkbox(key="ask_graph_rerank").set_value(True)
    submit = next(b for b in at.button if b.label == "Generate Answer")
    submit.click().run(timeout=30)
    assert not at.exception
    assert calls["question"] == "What is p53?"
    assert calls["top_k"] == 8 and calls["expand_graph"] is False
    assert calls["decompose"] is True and calls["graph_rerank"] is True
    text = "\n".join(str(m.value) for m in at.markdown)
    assert "p53 is a tumor suppressor" in text
    assert "A1" in text and "c1" in text
    assert at.session_state["ask_result"].citations[0].article_id == "A1"
    assert at.session_state["recent_queries"][0] == "What is p53?"


def test_invalid_empty_submission(monkeypatch) -> None:
    called = []

    def unexpected_call(*a, **k):
        called.append(1)
        return result()

    monkeypatch.setattr(ask_science, "answer_question", unexpected_call)
    at = ask_app()
    at.text_area(key="scientific_question").set_value("   ")
    next(b for b in at.button if b.label == "Generate Answer").click().run(timeout=30)
    assert called == []


def test_duplicate_guard() -> None:
    # `_submit` itself protects duplicates and blank direct calls.
    ask_science.st.session_state.clear()
    ask_science.st.session_state["ask_in_progress"] = True
    ask_science.st.session_state["scientific_question"] = "x"
    original = ask_science.answer_question
    called = []

    def unexpected_call(*a, **k):
        called.append(1)
        return result()

    ask_science.answer_question = unexpected_call
    try:
        ask_science._submit(question="x")
    finally:
        ask_science.answer_question = original
    assert called == []


def test_insufficient_evidence_and_api_failure(monkeypatch) -> None:
    monkeypatch.setattr(
        ask_science,
        "answer_question",
        lambda *a, **k: result().model_copy(update={"insufficient_evidence": True, "answer": "Insufficient evidence"}),
    )
    at = ask_app()
    at.text_area(key="scientific_question").set_value("x")
    next(b for b in at.button if b.label == "Generate Answer").click().run(timeout=30)
    assert any("Insufficient evidence" in str(x.value) for x in [*at.markdown, *at.warning])

    monkeypatch.setattr(ask_science, "answer_question", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    at = ask_app()
    at.text_area(key="scientific_question").set_value("x")
    next(b for b in at.button if b.label == "Generate Answer").click().run(timeout=30)
    assert not at.exception
    assert any("Unable to complete" in str(x.value) for x in at.error)


def test_session_result_preserves_query_and_retry(monkeypatch) -> None:
    monkeypatch.setattr(ask_science, "answer_question", lambda *a, **k: result())
    at = ask_app()
    at.text_area(key="scientific_question").set_value("What is p53?")
    next(b for b in at.button if b.label == "Generate Answer").click().run(timeout=30)
    assert at.text_area(key="scientific_question").value == "What is p53?"
    assert at.session_state["last_question"] == "What is p53?"
    retry = next(b for b in at.button if b.label == "Retry last question")
    retry.click().run(timeout=30)
    assert not at.exception

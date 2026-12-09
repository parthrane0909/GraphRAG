from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


def run_app() -> AppTest:
    at = AppTest.from_file(str(APP))
    at.run(timeout=30)
    assert not at.exception
    return at


def test_startup_and_six_sections_no_side_effects(monkeypatch) -> None:
    called = {"ingestion": False}
    monkeypatch.setattr(
        "streamlit_app.services.graphrag_service.answer_question", lambda *a, **k: called.update(ingestion=True)
    )
    run_app()
    app_source = APP.read_text(encoding="utf-8")
    for title in ("Overview", "Ask Science", "Knowledge Graph", "Pipeline", "Evaluation", "Research Library"):
        assert title in app_source
    assert called["ingestion"] is False

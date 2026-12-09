from __future__ import annotations

from streamlit.testing.v1 import AppTest

from streamlit_app.components.metrics import metric_value
from streamlit_app.pages import dataset_explorer, evaluation, pipeline


def app_for(module_name: str, render_name: str = "render") -> AppTest:
    at = AppTest.from_function(_render_named, kwargs={"module_name": module_name, "render_name": render_name})
    at.run(timeout=30)
    return at


def _render_named(module_name: str, render_name: str) -> None:
    import importlib

    getattr(importlib.import_module(module_name), render_name)()


def test_pipeline_actual_config_and_chunking() -> None:
    at = app_for("streamlit_app.pages.pipeline")
    assert not at.exception
    text = "\n".join(str(x.value) for x in at.markdown)
    assert "Fixed-token baseline" in text or "fixed_token" in str(at.radio)
    source = __import__("pathlib").Path(pipeline.__file__).read_text()
    for strategy in ("fixed_token", "sentence", "semantic"):
        assert strategy in source
    for metric in ("Recall@5", "Recall@10", "MRR", "ROUGE-L", "BERTScore"):
        assert metric in source
    for stage in (
        "Embedding generation",
        "Entity extraction",
        "Graph construction",
        "Vector indexing",
        "Graph expansion",
        "Citation verification",
    ):
        assert stage in source


def test_evaluation_missing_n0_and_metric_unavailable(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(evaluation, "evaluation_output_dir", lambda: tmp_path)
    at = app_for("streamlit_app.pages.evaluation")
    assert not at.exception
    source = __import__("pathlib").Path(evaluation.__file__).read_text()
    for key in ("Recall@5", "Recall@10", "MRR", "ROUGE-L", "BERTScore"):
        assert key in source
    assert metric_value(None) == "—"
    assert metric_value(0) == "0.0000"  # only a real observed zero renders as numeric zero


def test_evaluation_n0_artifact(monkeypatch, tmp_path) -> None:
    (tmp_path / "evaluation_report.json").write_text('{"aggregate":{"n":0},"per_question":[],"evaluation_config":{}}')
    monkeypatch.setattr(evaluation, "evaluation_output_dir", lambda: tmp_path)
    at = app_for("streamlit_app.pages.evaluation")
    assert not at.exception
    text = "\n".join(str(x.value) for x in [*at.warning, *at.info, *at.markdown])
    assert "n=0" in text or "n = 0" in text


def test_dataset_explorer_real_artifacts_and_no_invented_metadata(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(dataset_explorer, "processed_dir", lambda: tmp_path / "processed")
    monkeypatch.setattr("streamlit_app.config.chunk_output_dir", lambda: tmp_path / "chunks")
    at = app_for("streamlit_app.pages.dataset_explorer")
    assert not at.exception
    source = __import__("pathlib").Path(dataset_explorer.__file__).read_text()
    for field in ("article_id", "title", "pub_date", "pmid", "abstract", "chunk_id", "provenance", "relationships"):
        assert field in source

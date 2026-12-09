from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from streamlit_app.pages import ask_science, dashboard, dataset_explorer, evaluation, knowledge_graph, pipeline


def page_app(render) -> AppTest:
    # AppTest requires inspectable source; test helper itself is inspectable; wrapper source uses imports inside.
    at = AppTest.from_function(_render_page, kwargs={"render_name": render.__name__, "module_name": render.__module__})
    at.run(timeout=30)
    return at


def _render_page(render_name: str, module_name: str) -> None:
    import importlib

    render = getattr(importlib.import_module(module_name), render_name)
    render()


@pytest.mark.parametrize(
    "render,title",
    [
        (dashboard.render, "Dashboard"),
        (ask_science.render, "Ask Scientific Literature"),
        (knowledge_graph.render, "Knowledge Graph"),
        (pipeline.render, "Pipeline"),
        (evaluation.render, "Evaluation"),
        (dataset_explorer.render, "Dataset Explorer"),
    ],
)
def test_all_pages_render_without_exception(render, title) -> None:
    at = page_app(render)
    assert not at.exception


def test_navigation_source() -> None:
    app = __import__("streamlit_app.app", fromlist=["pages"]).REPO_ROOT
    # Real navigation tested with browser + AppTest app test; verify six st.Page registrations.
    source = (app / "streamlit_app" / "app.py").read_text()
    for url in ("dashboard", "ask-science", "knowledge-graph", "pipeline", "evaluation", "dataset-explorer"):
        assert url in source

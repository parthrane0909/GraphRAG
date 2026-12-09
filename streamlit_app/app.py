"""GraphRAG Science — Streamlit application.

Run from repository root:
    streamlit run streamlit_app/app.py

No dataset, graph ingestion, evaluation, model download, or external jobs run at startup.
Existing FastAPI remains independently runnable. Original Vue frontend remains as temporary reference.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Streamlit executes this file with streamlit_app/ (not repo root) on sys.path.
REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Streamlit registers this UI entry point as module `app`; backend also has package `app`.
# Remove only Streamlit's alias to THIS file, never a real backend app module.
_streamlit_app_alias = sys.modules.get("app")
_alias_file = getattr(_streamlit_app_alias, "__file__", None)
if _alias_file and Path(_alias_file).resolve() == Path(__file__).resolve():
    sys.modules.pop("app")

from streamlit_app.components.illustrations import svg_asset
from streamlit_app.components.navigation import inject_global_styles
from streamlit_app.config import BACKEND_ROOT, REPO_ROOT
from streamlit_app.pages import ask_science, dashboard, dataset_explorer, evaluation, knowledge_graph, pipeline
from streamlit_app.secrets import load_streamlit_secrets

st.set_page_config(
    page_title="GraphRAG Science",
    page_icon=str(REPO_ROOT / "streamlit_app" / "assets" / "scientific" / "graphrag-mark.svg"),
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={
        "Get Help": None,
        "Report a bug": None,
        "About": "GraphRAG for Scientific Literature — real PubMed evidence, Neo4j, Ollama; no fabricated data.",
    },
)

# Load Streamlit secrets only after st.set_page_config; process env + local .env remain supported.
load_streamlit_secrets()
inject_global_styles()

pages = [
    st.Page(dashboard.render, title="Overview", icon=":material/dashboard:", url_path="dashboard", default=True),
    st.Page(ask_science.render, title="Ask Science", icon=":material/search:", url_path="ask-science"),
    st.Page(knowledge_graph.render, title="Knowledge Graph", icon=":material/hub:", url_path="knowledge-graph"),
    st.Page(pipeline.render, title="Pipeline", icon=":material/account_tree:", url_path="pipeline"),
    st.Page(evaluation.render, title="Evaluation", icon=":material/analytics:", url_path="evaluation"),
    st.Page(
        dataset_explorer.render,
        title="Research Library",
        icon=":material/database:",
        url_path="dataset-explorer",
    ),
]

# Native page registration + routing, rendered through a restrained custom top navigation.
navigation = st.navigation(pages, position="hidden")

brand_icon = svg_asset("molecule")
st.markdown(
    '<div class="app-shell-spacer" aria-hidden="true"></div>',
    unsafe_allow_html=True,
)
header_cols = st.columns([1.35, 5.4, 1.25], vertical_alignment="center")
with header_cols[0]:
    st.markdown(
        f'''
<div class="graphrag-brand">
  <span class="brand-mark" aria-hidden="true">{brand_icon}</span>
  <span class="brand-wordmark">GraphRAG Science</span>
</div>
''',
        unsafe_allow_html=True,
    )
with header_cols[1]:
    nav_cols = st.columns(6, gap="small", vertical_alignment="center")
    nav_items = [
        ("Overview", pages[0], ":material/dashboard:"),
        ("Ask Science", pages[1], ":material/search:"),
        ("Knowledge Graph", pages[2], ":material/hub:"),
        ("Pipeline", pages[3], ":material/account_tree:"),
        ("Evaluation", pages[4], ":material/analytics:"),
        ("Research Library", pages[5], ":material/database:"),
    ]
    for col, (label, page, icon) in zip(nav_cols, nav_items):
        with col:
            st.page_link(page, label=label, icon=icon, width="stretch")
with header_cols[2]:
    st.markdown(
        '<div class="app-utility"><span class="status-dot"></span><span>Scientific evidence</span></div>',
        unsafe_allow_html=True,
    )

st.markdown('<div class="app-nav-rule"></div>', unsafe_allow_html=True)
navigation.run()

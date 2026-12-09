"""Original + licensed lightweight scientific SVG illustrations; no remote images or invented data."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "scientific"


@lru_cache(maxsize=32)
def svg_asset(name: str) -> str:
    """Read an app-owned/licensed SVG asset. Unknown names fall back safely."""
    safe = name.removesuffix(".svg")
    path = ASSETS / f"{safe}.svg"
    if safe not in {"animal-cell", "mitochondrion", "dna-helix", *SIMPLE_ICONS} or not path.exists():
        return SIMPLE_ICONS.get(safe, SIMPLE_ICONS["molecule"])
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return SIMPLE_ICONS.get(safe, SIMPLE_ICONS["molecule"])


SIMPLE_ICONS = {
    "molecule": '''<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="18" cy="32" r="5" fill="#D4D4D4" stroke="#070707"/><circle cx="46" cy="18" r="5" fill="#F5F5F5" stroke="#070707"/><circle cx="45" cy="46" r="5" fill="#D4D4D4" stroke="#070707"/><path d="M23 29 41 21M23 35l18 8M45 23v18" stroke="#5D5D5D" stroke-width="1.3"/></svg>''',
    "evidence": '''<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><rect x="12" y="10" width="40" height="44" rx="3" fill="#FAFAFA" stroke="#070707"/><path d="M20 22h24M20 31h24M20 40h15" stroke="#5D5D5D" stroke-width="1.4"/><circle cx="46" cy="45" r="5" fill="#F5F5F5" stroke="#070707"/></svg>''',
    "graph": '''<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M23 23 41 17M23 23l14 22M41 17l3 23" stroke="#A6A6A6" stroke-width="1.3"/><circle cx="23" cy="23" r="5" fill="#D4D4D4" stroke="#070707"/><circle cx="41" cy="17" r="4" fill="#F5F5F5" stroke="#070707"/><circle cx="37" cy="45" r="4" fill="#D4D4D4" stroke="#070707"/><circle cx="44" cy="40" r="3" fill="#F5F5F5" stroke="#070707"/></svg>''',
    "ai": '''<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><rect x="13" y="15" width="38" height="34" rx="4" fill="#FAFAFA" stroke="#070707"/><path d="M21 27h22M21 35h14" stroke="#5D5D5D" stroke-width="1.4"/><circle cx="45" cy="35" r="2.5" fill="#070707"/><path d="M32 8v7M24 11l4 4M40 11l-4 4" stroke="#A6A6A6" stroke-width="1.2"/></svg>''',
    "evaluation": '''<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><rect x="11" y="13" width="42" height="38" rx="3" fill="#FAFAFA" stroke="#070707"/><path d="M18 45V32M30 45V22M42 45V27" stroke="#5D5D5D" stroke-width="2"/><path d="M17 25h30" stroke="#A6A6A6" stroke-width="1.2"/></svg>''',
    "library": '''<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><rect x="11" y="12" width="12" height="40" rx="2" fill="#F5F5F5" stroke="#070707"/><rect x="27" y="12" width="12" height="40" rx="2" fill="#FAFAFA" stroke="#070707"/><path d="m42 14 8-2 5 38-8 2Z" fill="#F5F5F5" stroke="#070707"/><path d="M15 23h4M31 23h4M44 22l4-1" stroke="#A6A6A6"/></svg>''',
    "pipeline": '''<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="12" cy="32" r="4" fill="#D4D4D4" stroke="#070707"/><circle cx="32" cy="18" r="4" fill="#F5F5F5" stroke="#070707"/><circle cx="32" cy="46" r="4" fill="#F5F5F5" stroke="#070707"/><circle cx="52" cy="32" r="4" fill="#D4D4D4" stroke="#070707"/><path d="m15 30 13-9M49 30 36 21M15 34l13 9M49 34 36 43" stroke="#A6A6A6"/></svg>''',
}


def render_illustration(name: str, *, class_name: str = "") -> None:
    """Render inline app-authored/licensed SVG; no user content enters markup."""
    cls = f"scientific-illustration {class_name}".strip()
    st.markdown(f'<div class="{cls}" aria-hidden="true">{svg_asset(name)}</div>', unsafe_allow_html=True)


def render_hero_illustration() -> None:
    """Layered editorial hero: cell + mitochondrion + DNA-inspired forms; no generated scientific claims."""
    cell = svg_asset("animal-cell")
    mitochondria = svg_asset("mitochondrion")
    dna = svg_asset("dna-helix")
    st.markdown(
        f'''
<div class="hero-art" aria-label="Scientific illustration" role="img">
  <div class="hero-art-back">{cell}</div>
  <div class="hero-art-cell">{cell}</div>
  <div class="hero-art-mini hero-art-mini-a">{mitochondria}</div>
  <div class="hero-art-mini hero-art-mini-b">{dna}</div>
</div>
''',
        unsafe_allow_html=True,
    )

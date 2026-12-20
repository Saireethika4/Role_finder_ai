"""
ROLE FINDER AI — Streamlit Application Entry Point
Run with:  streamlit run app.py
"""
from __future__ import annotations

import sys
import os
import importlib

# Ensure the project root is always first on sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import streamlit as st

# ── Page config — MUST be the first Streamlit call ────────────────────────────
st.set_page_config(
    page_title="ROLE FINDER AI",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Sidebar gradient */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg,#0f2027 0%,#203a43 55%,#2c5364 100%);
}
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] .stMarkdown { color:#e0e0e0 !important; }
[data-testid="stSidebar"] .stButton>button {
    background:rgba(255,255,255,0.08);
    color:#e0e0e0 !important;
    border:1px solid rgba(255,255,255,0.15);
    border-radius:6px;
    text-align:left;
    font-size:0.93rem;
}
[data-testid="stSidebar"] .stButton>button:hover {
    background:rgba(255,255,255,0.20);
    color:#fff !important;
}
/* App header */
.rf-header {
    background:linear-gradient(90deg,#1F4E79,#2E86AB);
    color:white; padding:1rem 1.5rem;
    border-radius:10px; margin-bottom:1.1rem;
}
.rf-header h1{margin:0;font-size:1.85rem;letter-spacing:3px;}
.rf-header p {margin:.2rem 0 0 0;opacity:.85;font-size:.87rem;}
/* Metric cards */
[data-testid="stMetric"] {
    background:#f4f8fb;border-radius:8px;
    padding:.5rem 1rem;border-left:4px solid #1F4E79;
}
/* Primary buttons */
.stButton>button[kind="primary"] {
    background:#1F4E79 !important;color:white !important;
    border:none;border-radius:6px;font-weight:600;
}
.stButton>button[kind="primary"]:hover{background:#2E86AB !important;}
</style>
""", unsafe_allow_html=True)

# ── DB init ────────────────────────────────────────────────────────────────────
from database.db import init_db
init_db()

# ── Header ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="rf-header">
    <h1>🔎 ROLE FINDER AI</h1>
    <p>Discover who holds key roles at target companies · Public web sources only · ₹0 API budget</p>
</div>
""", unsafe_allow_html=True)

# ── Page map ───────────────────────────────────────────────────────────────────
# (display_label, module_path)  — label is used as the session_state key too
PAGES: list[tuple[str, str]] = [
    ("📊 Dashboard",    "dashboard.home"),
    ("🎯 Input",        "dashboard.inputs"),
    ("⚙️ Execution",   "dashboard.execution"),
    ("📋 Results",      "dashboard.results"),
    ("🔍 Review Queue", "dashboard.review"),
    ("📥 Export",       "dashboard.export"),
    ("📡 API Usage",    "dashboard.usage_monitor"),
]

# Default page
if "current_page" not in st.session_state:
    st.session_state["current_page"] = "📊 Dashboard"

# Auto-navigate to Execution when agent is triggered from Input
if st.session_state.get("run_agent"):
    st.session_state["current_page"] = "⚙️ Execution"

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🗺 Navigation")
    for label, _mod in PAGES:
        if st.button(label, key=f"nav_{label}", use_container_width=True):
            st.session_state["current_page"] = label
            st.rerun()

    st.divider()

    # Zero-cost badge (read-only config — cheap)
    from config.settings import ZERO_COST_MODE
    if ZERO_COST_MODE:
        st.success("🔒 Zero Cost Mode ON")
    else:
        st.warning("⚠️ Zero Cost Mode OFF")

    # Provider quick-status — cached so it only runs once per session
    @st.cache_resource(show_spinner=False, ttl=60)
    def _provider_status():
        from providers.ai_provider_manager import AIProviderManager
        from search.search_manager import SearchManager
        ai_avail   = [p["name"] for p in AIProviderManager().provider_status()  if p["available"]]
        srch_avail = [p["name"] for p in SearchManager().provider_status()      if p["available"]]
        return ai_avail, srch_avail

    ai_avail, srch_avail = _provider_status()

    st.markdown("**AI providers ready:**")
    if ai_avail:
        st.markdown("  ".join(f"`{n}`" for n in ai_avail))
    else:
        st.info("Using rule-based extraction. Add an AI key or start Ollama for AI assistance.")

    st.markdown("**Search providers ready:**")
    if srch_avail:
        st.markdown("  ".join(f"`{n}`" for n in srch_avail))
    else:
        st.warning("None — add a key or start SearXNG")

    st.divider()
    st.caption("v1.0.0 · Open-source · Free APIs only")

# ── Route ──────────────────────────────────────────────────────────────────────
current     = st.session_state.get("current_page", "📊 Dashboard")
_page_map   = {label: mod for label, mod in PAGES}
module_path = _page_map.get(current, "dashboard.home")

mod = importlib.import_module(module_path)
mod.render()

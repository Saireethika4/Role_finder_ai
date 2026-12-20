"""
Page 1 — Dashboard / Home.
KPI metrics + four Plotly charts.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from database.db import get_db
from database.repository import get_dashboard_stats, list_people, list_jobs


def render() -> None:
    st.markdown("## 📊 Dashboard")

    with get_db() as db:
        stats  = get_dashboard_stats(db)
        people = list_people(db)
        jobs   = list_jobs(db)

    # ── Row 1: core KPIs ───────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🏢 Companies",   stats["total_companies"])
    c2.metric("🎯 Roles",       stats["total_roles"])
    c3.metric("🔍 Total Searches", stats["total_searches"])
    c4.metric("👤 Identified",  stats["identified_people"])

    # ── Row 2: result KPIs ─────────────────────────────────────────────────────
    c5, c6, c7, c8 = st.columns(4)
    c5.metric("✅ Verified",      stats["verified_matches"])
    c6.metric("⏳ Pending Review", stats["pending_reviews"])
    c7.metric("❌ Not Found",     stats["not_found"])
    c8.metric("📈 Coverage",      f"{stats['coverage_pct']}%")

    st.divider()

    if not people and not jobs:
        st.info("No results yet. Go to **Input** to start the agent.")
        _show_quickstart()
        return

    if not people:
        st.info("Searches are queued but no candidates found yet.")
        return

    df = _people_to_df(people)

    col_a, col_b = st.columns(2)

    # ── Chart 1: Matches by Company ────────────────────────────────────────────
    with col_a:
        company_counts = (
            df.groupby("Company").size()
            .reset_index(name="Count")
            .sort_values("Count", ascending=False)
        )
        fig1 = px.bar(
            company_counts, x="Company", y="Count",
            title="Identified People by Company",
            color="Company",
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        fig1.update_layout(showlegend=False, height=320, margin=dict(t=40, b=20))
        st.plotly_chart(fig1, use_container_width=True)

    # ── Chart 2: Matches by Role ───────────────────────────────────────────────
    with col_b:
        role_counts = (
            df.groupby("Requested Role").size()
            .reset_index(name="Count")
            .sort_values("Count", ascending=False)
        )
        fig2 = px.bar(
            role_counts, x="Requested Role", y="Count",
            title="Identified People by Role",
            color="Requested Role",
            color_discrete_sequence=px.colors.qualitative.Pastel,
        )
        fig2.update_layout(showlegend=False, height=320, margin=dict(t=40, b=20))
        st.plotly_chart(fig2, use_container_width=True)

    col_c, col_d = st.columns(2)

    # ── Chart 3: Confidence Distribution ──────────────────────────────────────
    with col_c:
        conf_counts = df["Confidence Level"].value_counts().reset_index()
        conf_counts.columns = ["Level", "Count"]
        colour_map = {"High": "#2ECC71", "Medium": "#F39C12", "Low": "#E74C3C"}
        fig3 = px.pie(
            conf_counts, names="Level", values="Count",
            title="Confidence Distribution",
            color="Level", color_discrete_map=colour_map,
        )
        fig3.update_layout(height=320, margin=dict(t=40, b=20))
        st.plotly_chart(fig3, use_container_width=True)

    # ── Chart 4: Search Job Status ─────────────────────────────────────────────
    with col_d:
        status_map: dict[str, int] = {}
        for j in jobs:
            status_map[j.status] = status_map.get(j.status, 0) + 1
        status_df = pd.DataFrame(list(status_map.items()), columns=["Status", "Count"])
        status_colour = {
            "done":      "#2ECC71",
            "not_found": "#E74C3C",
            "running":   "#3498DB",
            "pending":   "#95A5A6",
            "error":     "#E67E22",
        }
        fig4 = px.pie(
            status_df, names="Status", values="Count",
            title="Search Job Status",
            color="Status", color_discrete_map=status_colour,
            hole=0.4,
        )
        fig4.update_layout(height=320, margin=dict(t=40, b=20))
        st.plotly_chart(fig4, use_container_width=True)

    # ── Recent results table ───────────────────────────────────────────────────
    st.subheader("🕐 Recent Results (last 10)")
    recent = df.tail(10)[["Company", "Requested Role", "Name", "Confidence Level", "Status"]].copy()
    st.dataframe(recent, use_container_width=True, hide_index=True)


def _people_to_df(people: list) -> pd.DataFrame:
    rows = []
    for p in people:
        rows.append({
            "Company":          p.company_name or "",
            "Requested Role":   p.requested_role or "",
            "Name":             p.name or "",
            "Confidence Level": p.confidence_level or "Low",
            "Status":           p.verification_status or "",
        })
    return pd.DataFrame(rows)


def _show_quickstart() -> None:
    st.markdown("### 🚀 Quick Start")
    st.markdown("""
1. **Go to Input** → enter roles and companies (defaults are pre-filled).
2. **Click Start Agent** → the agent searches public web sources.
3. **Review results** in the Results and Review Queue pages.
4. **Export** to Excel from the Export page.

**No API keys?** Start Ollama and SearXNG locally — see `README.md`.
    """)

"""
Page 6 — Export Results.

Download buttons for:
  • Full workbook (All Results + Verified + Needs Review + Not Found)
  • Verified matches only
  • Pending review only
  • Not-found records only

Fix: generated Excel bytes are stored in st.session_state so the
     download_button widget survives Streamlit's reruns.
"""
from __future__ import annotations

from datetime import datetime, timezone

import streamlit as st

from database.db import get_db
from database.repository import list_people, list_jobs
from utils.excel_export import export_to_excel


# ── helpers ───────────────────────────────────────────────────────────────────

def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")


def _generate_and_store(key: str, people: list, not_found_jobs: list | None = None) -> None:
    """Generate Excel bytes and cache them in session_state under *key*."""
    with st.spinner("Building workbook…"):
        st.session_state[key] = export_to_excel(people, not_found_jobs or [])


def _download_btn(label: str, state_key: str, filename: str) -> None:
    """Render a download button if bytes are ready in session_state."""
    data = st.session_state.get(state_key)
    if data:
        st.download_button(
            label=label,
            data=data,
            file_name=filename,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"dl_{state_key}",
        )


# ── page ──────────────────────────────────────────────────────────────────────

def render() -> None:
    st.markdown("## 📥 Export Results")

    with get_db() as db:
        people = list_people(db)
        jobs   = list_jobs(db)

    not_found_jobs = [j for j in jobs if j.status == "not_found"]
    signature = [(p.id, p.name, p.actual_title, p.linkedin_url, p.verification_status, p.reviewer_note, p.checked_date) for p in people] + [(j.id, j.updated_at) for j in jobs]
    if st.session_state.get("export_signature") != signature:
        for key in list(st.session_state):
            if key.startswith("xlsx_"):
                st.session_state.pop(key)
        st.session_state["export_signature"] = signature
    verified = [p for p in people if p.verification_status == "verified"]
    pending  = [p for p in people if p.verification_status in ("pending", "needs_review")]

    # ── Summary banner ─────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📋 Total Records", len(people))
    c2.metric("✅ Verified",      len(verified))
    c3.metric("⏳ Pending",       len(pending))
    c4.metric("❌ Not Found",     len(not_found_jobs))

    if not people and not not_found_jobs:
        st.info("No data to export yet — run the agent first.")
        return

    st.divider()

    # ── Full workbook ──────────────────────────────────────────────────────────
    st.subheader("📊 Full Workbook  (All Results · Verified · Needs Review · Not Found)")
    col_a, col_b = st.columns([1, 2])
    if col_a.button("🔨 Generate Full Workbook", key="gen_full"):
        _generate_and_store("xlsx_full", people, not_found_jobs)
    _download_btn(
        "⬇️ Download Full Workbook",
        "xlsx_full",
        f"role_finder_full_{_ts()}.xlsx",
    )

    st.divider()

    # ── Individual sheets ──────────────────────────────────────────────────────
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("✅ Verified Matches")
        if st.button("🔨 Generate", key="gen_verified"):
            _generate_and_store("xlsx_verified", verified)
        _download_btn(
            "⬇️ Download Verified",
            "xlsx_verified",
            f"role_finder_verified_{_ts()}.xlsx",
        )

    with col2:
        st.subheader("⏳ Pending Review")
        if st.button("🔨 Generate", key="gen_review"):
            _generate_and_store("xlsx_review", pending)
        _download_btn(
            "⬇️ Download Pending",
            "xlsx_review",
            f"role_finder_review_{_ts()}.xlsx",
        )

    col3, col4 = st.columns(2)

    with col3:
        st.subheader("❌ Not Found Records")
        if st.button("🔨 Generate", key="gen_nf"):
            _generate_and_store("xlsx_nf", [], not_found_jobs)
        _download_btn(
            "⬇️ Download Not Found",
            "xlsx_nf",
            f"role_finder_notfound_{_ts()}.xlsx",
        )

    with col4:
        st.subheader("🔁 Clear Cached Exports")
        st.caption("Free memory by clearing previously generated workbooks.")
        if st.button("🗑️ Clear Export Cache", key="clear_exports"):
            for k in ("xlsx_full", "xlsx_verified", "xlsx_review", "xlsx_nf"):
                st.session_state.pop(k, None)
            st.success("Export cache cleared.")
            st.rerun()

    # ── Preview table ──────────────────────────────────────────────────────────
    if people:
        st.divider()
        st.subheader("👁 Data Preview (first 20 rows)")
        import pandas as pd
        rows = []
        for p in people[:20]:
            rows.append({
                "Company":    p.company_name or "",
                "Role":       p.requested_role or "",
                "Name":       p.name or "",
                "Title":      p.actual_title or "",
                "Confidence": f"{p.confidence_score or 0:.1f} ({p.confidence_level or '—'})",
                "Status":     p.verification_status or "",
                "LinkedIn":   p.linkedin_url or "",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

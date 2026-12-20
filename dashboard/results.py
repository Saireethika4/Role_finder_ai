"""
Page 4 — Results Table.
Searchable, filterable table with colour-coded status and LinkedIn quick-links.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from database.db import get_db
from database.repository import list_people, list_jobs


def render() -> None:
    st.markdown("## 📋 Results")

    with get_db() as db:
        people = list_people(db)
        jobs   = list_jobs(db)

    missing = [{"Company": j.company.name, "Role": j.role.requested_role,
                "Status": j.status.replace("_", " ").upper(), "Attempts": j.attempts}
               for j in jobs if j.status in ("not_found", "error", "stopped")]
    if missing:
        st.subheader("Searches without results")
        st.caption("ERROR means search failed or returned only unrelated pages. Try the full company name and check API Usage. NOT FOUND means no supported candidate was extracted.")
        st.dataframe(pd.DataFrame(missing), hide_index=True)
    if not people:
        st.info("No results yet. Run the agent from the **Input** page.")
        return

    # ── Build dataframe ────────────────────────────────────────────────────────
    rows = []
    for p in people:
        rows.append({
            "ID":             p.id,
            "Company":        p.company_name or "",
            "Requested Role": p.requested_role or "",
            "Person":         p.name or "",
            "Actual Title":   p.actual_title or "",
            "LinkedIn URL":   p.linkedin_url or "",
            "Confidence":     round(p.confidence_score or 0.0, 1),
            "Level":          p.confidence_level or "",
            "Sources":        " | ".join(p.source_urls or []),
            "Checked Date":   p.checked_date.strftime("%Y-%m-%d") if p.checked_date else "",
            "Status":         p.verification_status or "",
            "AI Provider":    p.ai_provider or "",
        })
    df = pd.DataFrame(rows)

    # ── Filters ────────────────────────────────────────────────────────────────
    with st.expander("🔎 Filters", expanded=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            companies = ["All"] + sorted(df["Company"].unique().tolist())
            sel_company = st.selectbox("Company", companies, key="res_company")
        with col2:
            roles = ["All"] + sorted(df["Requested Role"].unique().tolist())
            sel_role = st.selectbox("Role", roles, key="res_role")
        with col3:
            statuses = ["All"] + sorted(df["Status"].unique().tolist())
            sel_status = st.selectbox("Status", statuses, key="res_status")

        col4, col5 = st.columns(2)
        with col4:
            min_conf = st.slider("Min Confidence", 0, 100, 0, key="res_conf")
        with col5:
            search_name = st.text_input("Search by name", "", key="res_name")

    filtered = df.copy()
    if sel_company != "All":
        filtered = filtered[filtered["Company"] == sel_company]
    if sel_role != "All":
        filtered = filtered[filtered["Requested Role"] == sel_role]
    if sel_status != "All":
        filtered = filtered[filtered["Status"] == sel_status]
    filtered = filtered[filtered["Confidence"] >= min_conf]
    if search_name:
        filtered = filtered[
            filtered["Person"].str.contains(search_name, case=False, na=False, regex=False)
        ]

    # ── Summary row ────────────────────────────────────────────────────────────
    total_jobs = len(jobs)
    not_found  = sum(1 for j in jobs if j.status == "not_found")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Showing", len(filtered))
    c2.metric("Total Identified", len(people))
    c3.metric("Total Jobs", total_jobs)
    c4.metric("Not Found", not_found)

    st.divider()

    # ── Styled table ───────────────────────────────────────────────────────────
    _STATUS_COLOURS = {
        "verified":    "background-color:#C6EFCE;color:#276221",
        "needs_review":"background-color:#FFEB9C;color:#9C6500",
        "pending":     "background-color:#FFEB9C;color:#9C6500",
        "rejected":    "background-color:#FFC7CE;color:#9C0006",
        "not_found":   "background-color:#D9D9D9;color:#595959",
    }

    def _colour_status(val: str) -> str:
        return _STATUS_COLOURS.get(str(val).lower(), "")

    display_df = filtered.reset_index(drop=True)

    # pandas ≥2.1 uses .map(), older uses .applymap()
    try:
        styled = (
            display_df.style
            .map(_colour_status, subset=["Status"])
            .format({"Confidence": "{:.1f}"})
        )
    except AttributeError:  # pandas < 2.1 fallback
        styled = (
            display_df.style
            .applymap(_colour_status, subset=["Status"])  # type: ignore[attr-defined]
            .format({"Confidence": "{:.1f}"})
        )

    st.dataframe(styled, use_container_width=True, height=460)

    # ── LinkedIn quick-links ───────────────────────────────────────────────────
    linkedin_rows = filtered[filtered["LinkedIn URL"].str.startswith("http", na=False)]
    if not linkedin_rows.empty:
        with st.expander(f"🔗 LinkedIn Quick Links ({len(linkedin_rows)})", expanded=False):
            for _, row in linkedin_rows.iterrows():
                st.markdown(
                    f"**{row['Person']}** · {row['Company']} · *{row['Requested Role']}*  \n"
                    f"[{row['LinkedIn URL']}]({row['LinkedIn URL']})"
                )
    else:
        st.caption("No LinkedIn URLs found in this result set.")

    # ── Evidence details ───────────────────────────────────────────────────────
    with st.expander("📄 Evidence Details (select a row ID from the table, then enter below)", expanded=False):
        pick_id = st.number_input("Person ID", min_value=1, step=1, key="res_pick_id")
        if st.button("Show Evidence", key="res_show_ev"):
            with get_db() as db:
                from database.repository import get_person
                person = get_person(db, int(pick_id))
            if person:
                st.markdown(f"**{person.name}** @ {person.company_name}")
                st.markdown(f"**Title:** {person.actual_title or '—'}")
                st.markdown(f"**Confidence:** {person.confidence_score:.1f} ({person.confidence_level})")
                st.markdown(f"**Reason:** {person.confidence_reason or '—'}")
                st.markdown(f"**Evidence:** {person.evidence_summary or '—'}")
                if person.source_urls:
                    st.markdown("**Sources:**")
                    for s in person.source_urls:
                        st.markdown(f"- [{s}]({s})")
            else:
                st.warning(f"No person found with ID {pick_id}.")

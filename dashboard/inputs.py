"""
Page 2 — Input.
Accept roles and companies, validate, preview, then launch the agent.
"""
from __future__ import annotations

import io
import pandas as pd
import streamlit as st
from agent.job_planner import JobPlanner

DEFAULT_ROLES     = ["Head of HR", "CTO", "Marketing Director", "HR Manager", "CEO", "CFO"]
DEFAULT_COMPANIES = ["Infosys", "Zoho", "Swiggy", "TCS", "Wipro"]


def render() -> None:
    st.markdown("## 🎯 Input — Define Search Scope")

    # ── Role input ─────────────────────────────────────────────────────────────
    st.caption("Any role or company is supported. Try HR for a broad search or HR Manager for a specific title. For ambiguous companies, use the full trading name.")
    st.subheader("Job Roles")
    col1, col2 = st.columns([2, 1])
    with col1:
        roles_text = st.text_area(
            "Enter one role per line",
            value="\n".join(DEFAULT_ROLES),
            height=180,
            key="roles_input",
        )
    with col2:
        st.markdown("**Examples**")
        for r in DEFAULT_ROLES:
            st.markdown(f"- {r}")

    # ── Company input ──────────────────────────────────────────────────────────
    st.subheader("Target Companies")
    col3, col4 = st.columns([2, 1])
    with col3:
        companies_text = st.text_area(
            "Enter one company per line",
            value="\n".join(DEFAULT_COMPANIES),
            height=180,
            key="companies_input",
        )
    with col4:
        st.markdown("**Examples**")
        for c in DEFAULT_COMPANIES:
            st.markdown(f"- {c}")

    # ── CSV upload ─────────────────────────────────────────────────────────────
    st.subheader("Or Upload a CSV")
    uploaded = st.file_uploader(
        "CSV with 'role' and/or 'company' columns",
        type=["csv"],
        key="csv_upload",
    )
    if uploaded:
        try:
            df = pd.read_csv(io.StringIO(uploaded.getvalue().decode("utf-8-sig")), dtype=str)
            df.columns = df.columns.str.strip().str.lower()
            if not {"role", "company"}.intersection(df.columns):
                st.error("Include a role or company column.")
                return
            if "role" in df.columns:
                roles_text = "\n".join(df["role"].dropna().astype(str).tolist())
                st.success(f"Loaded {df['role'].dropna().count()} roles from CSV.")
            if "company" in df.columns:
                companies_text = "\n".join(df["company"].dropna().astype(str).tolist())
                st.success(f"Loaded {df['company'].dropna().count()} companies from CSV.")
        except Exception as e:
            st.error(f"CSV parse error: {e}")
            return

    # ── Parse ──────────────────────────────────────────────────────────────────
    roles     = [r.strip() for r in roles_text.strip().splitlines()     if r.strip()]
    companies = [c.strip() for c in companies_text.strip().splitlines() if c.strip()]

    errors: list[str] = []
    if not roles:
        errors.append("Please enter at least one role.")
    if not companies:
        errors.append("Please enter at least one company.")

    # ── Preview ────────────────────────────────────────────────────────────────
    if roles and companies:
        st.subheader("Preview — Search Tasks")
        preview_rows = [{"Company": t.company, "Role": t.requested_role} for t in JobPlanner().plan(roles, companies)]
        st.dataframe(pd.DataFrame(preview_rows), use_container_width=True, height=240)
        st.info(f"**{len(preview_rows)} total search tasks** will be created.")

    for err in errors:
        st.error(err)

    # ── Start button ───────────────────────────────────────────────────────────
    st.divider()
    thread = st.session_state.get("_agent_thread")
    if thread and thread.is_alive():
        st.info("A run is active. Open Execution to monitor or stop it.")
        return
    if st.button("🚀 Start Agent", type="primary", disabled=bool(errors), key="start_agent_btn"):
        # Save to session state so execution page can read them
        st.session_state["agent_roles"]     = roles
        st.session_state["agent_companies"] = companies
        # Reset any previous run state
        st.session_state.pop("agent_state",    None)
        st.session_state.pop("_agent_thread",  None)
        st.session_state.pop("_runner_box",    None)
        # Navigate to execution page — key MUST match PAGES tuple in app.py exactly
        st.session_state["current_page"] = "⚙️ Execution"
        st.session_state["run_agent"]    = True
        st.rerun()

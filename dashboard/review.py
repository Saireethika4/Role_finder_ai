"""
Page 5 — Review Queue.
Approve, reject, edit, note, or mark-not-found for each pending candidate.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from database.db import get_db
from database.models import Person
from verification.evidence import profile
from database.repository import list_people, update_person_review


def render() -> None:
    st.markdown("## 🔍 Review Queue")

    with get_db() as db:
        all_people = list_people(db)

    pending = [
        p for p in all_people
        if p.verification_status in ("pending", "needs_review")
    ]
    verified = [p for p in all_people if p.verification_status == "verified"]
    rejected = [p for p in all_people if p.verification_status == "rejected"]

    # ── Summary row ────────────────────────────────────────────────────────────
    c1, c2, c3 = st.columns(3)
    c1.metric("⏳ Pending Review", len(pending))
    c2.metric("✅ Verified",       len(verified))
    c3.metric("❌ Rejected",       len(rejected))

    st.divider()

    if not pending:
        st.success("✅ No candidates pending review — inbox is clear!")
        if verified:
            st.info(f"{len(verified)} verified candidate(s) are in the Results page.")
        return

    # ── Batch quick-actions ────────────────────────────────────────────────────
    with st.expander("⚡ Batch Actions", expanded=False):
        st.warning("These actions apply to ALL pending candidates at once.")
        col_ba, col_bb = st.columns(2)
        if col_ba.button("✅ Approve All Pending", key="approve_all"):
            with get_db() as db:
                for p in pending:
                    update_person_review(db, p.id, "approved", "Batch approved", "verified")
            st.success("All pending candidates approved.")
            st.rerun()
        if col_bb.button("❌ Reject All Pending", key="reject_all"):
            with get_db() as db:
                for p in pending:
                    update_person_review(db, p.id, "rejected", "Batch rejected", "rejected")
            st.warning("All pending candidates rejected.")
            st.rerun()

    # ── Individual review cards ────────────────────────────────────────────────
    st.markdown(f"**{len(pending)} candidate(s) need review:**")

    for person in pending:
        conf_score = person.confidence_score or 0.0
        conf_level = person.confidence_level or "Low"
        badge = {"High": "🟢", "Medium": "🟡", "Low": "🔴"}.get(conf_level, "⚪")

        header = (
            f"{badge} **{person.name}**  ·  "
            f"{person.company_name}  ·  "
            f"*{person.requested_role}*  ·  "
            f"Confidence: {conf_score:.1f} ({conf_level})"
        )
        with st.expander(header, expanded=False):
            # ── Detail columns ─────────────────────────────────────────────────
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Actual Title:** {person.actual_title or '—'}")
                st.markdown(f"**Confidence Reason:** {person.confidence_reason or '—'}")
                st.markdown(f"**AI Provider:** {person.ai_provider or '—'}")
                st.markdown(f"**Search Provider:** {person.search_provider or '—'}")
            with col2:
                if person.linkedin_url:
                    st.markdown(f"**LinkedIn:** [{person.linkedin_url[:60]}]({person.linkedin_url})")
                else:
                    st.markdown("**LinkedIn:** —")
                st.markdown(
                    f"**Checked:** "
                    f"{person.checked_date.strftime('%Y-%m-%d %H:%M') if person.checked_date else '—'}"
                )
                if person.reviewer_note:
                    st.info(f"Previous note: {person.reviewer_note}")

            # ── Evidence ───────────────────────────────────────────────────────
            if person.evidence_summary:
                st.markdown(f"**Evidence:** {person.evidence_summary[:400]}")

            # ── Sources ────────────────────────────────────────────────────────
            sources = person.source_urls or []
            if sources:
                st.markdown("**Sources:**")
                for s in sources[:3]:
                    st.markdown(f"- [{s[:90]}]({s})")

            # ── Action area ────────────────────────────────────────────────────
            st.markdown("---")
            note = st.text_area(
                "Add a note (optional)",
                key=f"note_{person.id}",
                height=68,
                placeholder="Enter reviewer note here…",
            )

            with st.form(f"edit_{person.id}"):
                name = st.text_input("Person name", person.name, key=f"name_{person.id}").strip()
                title = st.text_input("Actual title", person.actual_title or "", key=f"title_{person.id}").strip()
                link = st.text_input("Public LinkedIn URL", person.linkedin_url or "", key=f"url_{person.id}").strip()
                if st.form_submit_button("Save changes"):
                    if not name or not title or (link and not profile(link)):
                        st.error("Enter a name, title and a valid public profile URL or leave the link blank.")
                    else:
                        with get_db() as db:
                            row = db.get(Person, person.id)
                            row.name, row.actual_title, row.linkedin_url = name, title, profile(link)
                            row.confidence_score, row.confidence_level = 0, "Unscored"
                            row.confidence_reason = "Edited by reviewer. Check the original sources."
                            update_person_review(db, person.id, "edited", note, "needs_review")
                        st.rerun()

            col_a, col_b, col_c, col_d = st.columns(4)

            if col_a.button("✅ Approve", key=f"approve_{person.id}", type="primary"):
                with get_db() as db:
                    update_person_review(db, person.id, "approved", note or "", "verified")
                st.success(f"✅ {person.name} → Verified")
                st.rerun()

            if col_b.button("❌ Reject", key=f"reject_{person.id}"):
                with get_db() as db:
                    update_person_review(db, person.id, "rejected", note or "", "rejected")
                st.warning(f"❌ {person.name} → Rejected")
                st.rerun()

            if col_c.button("🚫 Not Found", key=f"notfound_{person.id}"):
                with get_db() as db:
                    update_person_review(db, person.id, "not_found", note or "", "not_found")
                st.info(f"🚫 {person.name} → Not Found")
                st.rerun()

            if col_d.button("💬 Save Note", key=f"savenote_{person.id}"):
                if note:
                    with get_db() as db:
                        update_person_review(db, person.id, "noted", note)
                    st.success("Note saved.")
                    st.rerun()
                else:
                    st.error("Please enter a note first.")

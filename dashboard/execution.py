"""
Page 3 — Agent Execution.

Safe threading model for Streamlit:
 - Agent runs in a daemon thread.
 - Thread writes ONLY to a plain dict stored in st.session_state["agent_state"].
 - Streamlit main thread reads that dict and refreshes via st_autorefresh.
 - The thread never touches st.session_state directly (causes ScriptRunContext errors).
"""
from __future__ import annotations

import threading
import streamlit as st

from agent.agent_runner import AgentRunner
from agent.job_planner import JobPlanner
from database.db import init_db

POLL_MS = 2000  # autorefresh interval while running


# ── Shared state helpers ───────────────────────────────────────────────────────

def _blank_state() -> dict:
    return {
        "company":        "",
        "role":           "",
        "search_provider": "—",
        "ai_model":       "—",
        "stage":          "Starting…",
        "attempt":        0,
        "candidates":     0,
        "log_lines":      [],
        "tasks_done":     0,
        "total_tasks":    0,
        "done":           False,
        "summary":        {},
    }


def _state() -> dict:
    if "agent_state" not in st.session_state:
        st.session_state["agent_state"] = _blank_state()
    return st.session_state["agent_state"]


# ── Background worker ──────────────────────────────────────────────────────────

def _run_agent_thread(tasks: list, state: dict, runner_box: list) -> None:
    """
    Runs entirely in a daemon thread.
    Writes ONLY into the *state* dict (plain Python object).
    Never accesses st.session_state.
    """
    try:
        _execute(tasks, state, runner_box)
    except Exception as exc:
        state["error"] = f"Agent failed ({type(exc).__name__}). Check the server log and retry."
        import logging
        logging.exception("Agent failed")
    finally:
        state["done"] = True


def _execute(tasks, state, runner_box):
    state["total_tasks"] = len(tasks)
    init_db()

    runner = AgentRunner()
    runner_box.append(runner)
    if state.get("stop"):
        runner.stop()
               # pass runner back to main thread via list

    completed_count = [0]               # mutable container for closure

    def on_status(company, role, search_prov, ai_model, stage,
                  attempt, candidates, log_line):
        state["company"]         = company
        state["role"]            = role
        state["search_provider"] = search_prov or "—"
        state["ai_model"]        = ai_model or "—"
        state["stage"]           = stage
        state["attempt"]         = attempt
        state["candidates"]      = candidates
        if log_line:
            state["log_lines"].append(log_line)
            state["log_lines"] = state["log_lines"][-40:]
        # update task progress when stage transitions to Done or Not Found
        if stage in ("Done", "Not Found", "Skipped (cached)"):
            completed_count[0] += 1
            state["tasks_done"] = completed_count[0]

    summary = runner.run(tasks, on_status=on_status)
    state["summary"]    = summary
    state["tasks_done"] = summary.get("completed", 0)



# ── Page renderer ──────────────────────────────────────────────────────────────

def render() -> None:
    st.markdown("## ⚙️ Agent Execution")

    roles:     list[str] = st.session_state.get("agent_roles",     [])
    companies: list[str] = st.session_state.get("agent_companies", [])

    if not roles or not companies:
        st.info("👈 Go to **Input**, fill in roles and companies, then click **Start Agent**.")
        return

    tasks = JobPlanner().plan(roles, companies)
    if not tasks:
        st.error("No valid tasks generated — check your input.")
        return

    s = _state()

    # ── Launch thread once ─────────────────────────────────────────────────────
    thread: threading.Thread | None = st.session_state.get("_agent_thread")
    running = thread is not None and thread.is_alive()

    if not running and not s["done"]:
        # Fresh start: reset state
        st.session_state["agent_state"] = _blank_state()
        s = _state()

        runner_box: list = []
        t = threading.Thread(
            target=_run_agent_thread,
            args=(tasks, s, runner_box),
            daemon=True,
        )
        t.start()
        st.session_state["_agent_thread"]  = t
        st.session_state["_runner_box"]    = runner_box
        st.session_state.pop("run_agent", None)   # clear trigger flag

    # ── Summary banner ─────────────────────────────────────────────────────────
    total = s["total_tasks"] or len(tasks)
    st.markdown(
        f"**{total} task{'s' if total != 1 else ''}** · "
        f"Companies: `{'`, `'.join(companies)}` · "
        f"Roles: `{'`, `'.join(roles)}`"
    )

    # ── Stop button ────────────────────────────────────────────────────────────
    if not s["done"]:
        if st.button("⛔ Stop Agent", key="stop_btn"):
            runner_box = st.session_state.get("_runner_box", [])
            s["stop"] = True
            if runner_box:
                runner_box[0].stop()
            st.warning("⏸ Stop requested — waiting for the current request to finish.")

    # ── Active run UI ──────────────────────────────────────────────────────────
    if not s["done"]:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("🏢 Company",      s["company"]  or "—")
        m2.metric("🎯 Role",         s["role"]     or "—")
        m3.metric("🔍 Search",       s["search_provider"])
        m4.metric("🤖 AI Model",     s["ai_model"])

        m5, m6, m7, m8 = st.columns(4)
        m5.metric("📍 Stage",        s["stage"])
        m6.metric("🔁 Attempt",      s["attempt"])
        m7.metric("👤 Candidates",   s["candidates"])
        m8.metric("✅ Tasks Done",   f"{s['tasks_done']}/{total}")

        pct = s["tasks_done"] / max(total, 1)
        st.progress(pct, text=f"Progress: {s['tasks_done']}/{total} tasks")

        st.markdown("**📋 Execution Log**")
        log_text = "\n".join(s["log_lines"]) if s["log_lines"] else "Waiting for agent to start…"
        st.code(log_text, language=None)

        # Auto-refresh
        try:
            from streamlit_autorefresh import st_autorefresh  # type: ignore
            st_autorefresh(interval=POLL_MS, key="exec_ar")
        except ImportError:
            st.caption(
                "💡 Install `streamlit-autorefresh` for live updates: "
                "`pip install streamlit-autorefresh`"
            )
            if st.button("🔄 Refresh now", key="manual_refresh"):
                st.rerun()

    # ── Completed UI ───────────────────────────────────────────────────────────
    else:
        summary = s["summary"]
        if s.get("error"):
            st.error(s["error"])
        elif summary.get("failed"):
            st.error(f"{summary['failed']} searches failed. Check API Usage and the execution log.")
        elif s["tasks_done"] < total:
            st.warning("Agent stopped before all tasks finished.")
        else:
            st.success("Agent run complete!")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Tasks",   summary.get("total_tasks",  total))
        c2.metric("Completed",     summary.get("completed",    0))
        c3.metric("Not Found",     summary.get("not_found",    0))
        c4.metric("People Found",  summary.get("people_found", 0))

        st.progress(s["tasks_done"] / total, text=f"{s['tasks_done']}/{total} tasks completed")

        if s["log_lines"]:
            with st.expander("📋 Full Execution Log", expanded=False):
                st.code("\n".join(s["log_lines"]), language=None)

        st.divider()
        col_r, col_e, col_a = st.columns(3)
        if col_r.button("📋 View Results", type="primary", key="go_results"):
            st.session_state["current_page"] = "📋 Results"
            st.rerun()
        if col_e.button("📥 Export Excel", key="go_export"):
            st.session_state["current_page"] = "📥 Export"
            st.rerun()
        if col_a.button("🔁 Run Again", key="run_again"):
            st.session_state["agent_state"] = _blank_state()
            st.session_state.pop("_agent_thread", None)
            st.session_state.pop("_runner_box",   None)
            st.session_state["run_agent"] = True
            st.rerun()

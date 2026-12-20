"""
Page 7 — API Usage Monitor.
Shows provider availability, request statistics, and switching history.
Never exposes API keys.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from database.db import get_db
from database.repository import list_api_usage
from providers.ai_provider_manager import AIProviderManager
from search.search_manager import SearchManager
from providers.ollama_provider import OllamaProvider
from utils.caching import cache_stats
from config.settings import ZERO_COST_MODE


def render() -> None:
    st.markdown("## 📡 API Usage Monitor")

    # ── Zero-cost banner ───────────────────────────────────────────────────────
    if ZERO_COST_MODE:
        st.success("🔒 **ZERO COST MODE is ACTIVE** — only free providers and local tools are used.")
    else:
        st.warning(
            "⚠️ **ZERO_COST_MODE is OFF.**  "
            "Ensure all configured providers are free-tier only."
        )

    col_refresh, _ = st.columns([1, 5])
    if col_refresh.button("🔄 Refresh", key="usage_refresh"):
        st.cache_resource.clear()
        st.rerun()

    st.divider()

    # Instantiate managers (read-only — no calls made)
    from search.search_manager import switches
    from config.settings import LOCAL_ONLY, OFFLINE
    st.caption("Offline cache only" if OFFLINE else "Local providers only" if LOCAL_ONLY else "Free accounts enabled by configuration")
    runners = st.session_state.get("_runner_box") or []
    ai_manager    = runners[0]._ai if runners else AIProviderManager()
    search_manager = runners[0]._search if runners else SearchManager()
    ollama         = OllamaProvider()

    # ── AI Provider Status ─────────────────────────────────────────────────────
    st.subheader("🤖 AI Providers")
    ai_rows = []
    for p in ai_manager.provider_status():
        ai_rows.append({
            "Provider": p["name"].upper(),
            "Status":   "✅ Available" if p["available"] else "❌ Unavailable",
            "Model":    p.get("model", "—"),
            "Active":   "🌟 Yes" if p["name"] == ai_manager.active_provider_name else "",
        })
    st.dataframe(pd.DataFrame(ai_rows), use_container_width=True, hide_index=True)

    # ── Search Provider Status ─────────────────────────────────────────────────
    st.subheader("🔍 Search Providers")
    search_rows = []
    for p in search_manager.provider_status():
        search_rows.append({
            "Provider": p["name"].upper(),
            "Status":   "✅ Available" if p["available"] else "❌ Unavailable",
            "Active":   "🌟 Yes" if p["name"] == search_manager.active_provider else "",
        })
    st.dataframe(pd.DataFrame(search_rows), use_container_width=True, hide_index=True)

    # ── Ollama local models ────────────────────────────────────────────────────
    st.subheader("🦙 Ollama (Local AI)")
    local_models = ollama.list_local_models()
    if local_models:
        st.success(f"Ollama running. Available models: **{', '.join(local_models)}**")
    else:
        st.info(
            "Ollama is not running or has no models pulled.  \n"
            "Start it with: `ollama serve`  \n"
            "Pull a model with: `ollama pull llama3.2`"
        )

    # ── All-unavailable alert ──────────────────────────────────────────────────
    all_ai_unavailable = all(not p["available"] for p in ai_manager.provider_status())
    if all_ai_unavailable:
        st.info("Rule-based extraction is active. Ollama or an eligible free AI account is optional.")

    all_search_unavailable = all(not p["available"] for p in search_manager.provider_status())
    if all_search_unavailable:
        st.error(
            "🚨 **ALL search providers are unavailable.**  \n"
            "Start SearXNG (`docker compose up -d`) or add a Tavily/Exa key in `.env`."
        )

    st.divider()

    # ── DB request statistics ──────────────────────────────────────────────────
    st.subheader("📊 Lifetime Request Statistics")
    with get_db() as db:
        usage_records = list_api_usage(db)

    if usage_records:
        rows = []
        for u in usage_records:
            rows.append({
                "Type":           u.provider_type or "—",
                "Provider":       u.provider_name or "—",
                "Model":          u.model_name or "—",
                "Total Requests": u.requests_made or 0,
                "✅ Successes":   u.successful_requests or 0,
                "❌ Failures":    u.failed_requests or 0,
                "⚠️ Rate Limits": u.rate_limit_errors or 0,
                "Last Used":      u.last_used.strftime("%Y-%m-%d %H:%M") if u.last_used else "—",
            })
        usage_df = pd.DataFrame(rows)
        # Totals row
        totals = {
            "Type": "TOTAL", "Provider": "", "Model": "",
            "Total Requests": usage_df["Total Requests"].sum(),
            "✅ Successes":   usage_df["✅ Successes"].sum(),
            "❌ Failures":    usage_df["❌ Failures"].sum(),
            "⚠️ Rate Limits": usage_df["⚠️ Rate Limits"].sum(),
            "Last Used": "",
        }
        usage_df = pd.concat([usage_df, pd.DataFrame([totals])], ignore_index=True)
        st.dataframe(usage_df, use_container_width=True, hide_index=True)
    else:
        st.info("No API calls recorded yet. Run the agent first.")

    # ── Provider switch history (session) ──────────────────────────────────────
    st.subheader("🔄 Provider Switch History (this session)")
    history = ai_manager.switch_history() + switches
    if history:
        hist_rows = [
            {
                "From":   h.get("from", "—"),
                "To":     h.get("to", "—"),
                "Reason": h.get("reason", "—"),
            }
            for h in history
        ]
        st.dataframe(pd.DataFrame(hist_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No provider switches this session.")

    # ── Search provider session usage ──────────────────────────────────────────
    st.subheader("📈 Search Provider Usage (this session)")
    s_stats = search_manager.usage_stats()
    if s_stats:
        s_df = pd.DataFrame(s_stats).T.reset_index().rename(columns={"index": "Provider"})
        st.dataframe(s_df, use_container_width=True, hide_index=True)
    else:
        st.info("No searches performed yet.")

    # ── Cache stats ────────────────────────────────────────────────────────────
    st.subheader("💾 Cache Statistics")
    try:
        c_stats = cache_stats()
        if c_stats:
            c_rows = [
                {"Namespace": ns, **vals}
                for ns, vals in c_stats.items()
            ]
            st.dataframe(pd.DataFrame(c_rows), use_container_width=True, hide_index=True)
        else:
            st.info("Cache is empty.")
    except Exception as exc:
        st.warning(f"Could not read cache stats: {exc}")

"""
Verification engine.

Runs both a deterministic rule check and an optional LLM verification pass.
Never auto-classifies a candidate as 'verified' on LLM output alone —
the rule-based score must meet CONFIDENCE_MEDIUM first.

Status rules
────────────
score >= 85 AND title sim >= 0.7           → verified
score >= CONFIDENCE_MEDIUM (60)            → needs_review
score < CONFIDENCE_MEDIUM                  → rejected  (not needs_review)
"""
from __future__ import annotations

from verification.evidence import corroborated, publisher
import logging
from typing import Optional

from verification.confidence_scorer import compute_confidence, title_similarity
from config.settings import CONFIDENCE_MEDIUM, CONFIDENCE_HIGH

logger = logging.getLogger(__name__)


def _snippet_mentions(snippet: str, term: str) -> bool:
    if not term:
        return False
    return term.lower() in (snippet or "").lower()


def verify_candidate(
    name: str,
    actual_title: str,
    requested_role: str,
    company_name: str,
    source_urls: list[str],
    snippets: list[str],
    ai_provider_manager=None,
) -> dict:
    """
    Returns:
    {
        "status":           "verified" | "needs_review" | "rejected",
        "confidence_score": float (0–100),
        "confidence_level": "High" | "Medium" | "Low",
        "confidence_reason": str,
        "evidence_summary": str,
    }
    """
    combined_text = " ".join(s for s in snippets if s)

    # ── Deterministic checks ──────────────────────────────────────────────────
    name_in_snippets    = _snippet_mentions(combined_text, name.split()[0] if name else "")
    company_in_snippets = _snippet_mentions(combined_text, company_name.split()[0] if company_name else "")

    score, level, reason = compute_confidence(
        name=name,
        actual_title=actual_title,
        requested_role=requested_role,
        company_name=company_name,
        source_urls=source_urls,
        snippet_mentions_company=company_in_snippets,
        snippet_mentions_name=name_in_snippets,
        source_count=len({publisher(u) for u in source_urls}),
    )

    sim = title_similarity(requested_role, actual_title)

    # ── Assign initial status ─────────────────────────────────────────────────
    if score >= CONFIDENCE_HIGH and sim >= 0.7:
        status = "verified"
    elif score >= CONFIDENCE_MEDIUM:
        status = "needs_review"
    else:
        status = "rejected"          # ← low confidence → rejected, not needs_review

    # ── Build evidence summary ────────────────────────────────────────────────
    evidence_parts = [s[:200] for s in snippets[:2] if s and len(s) > 20]
    evidence_summary = " | ".join(evidence_parts)

    # ── Optional LLM pass ────────────────────────────────────────────────────
    # Only called when score already meets CONFIDENCE_MEDIUM (avoids wasting tokens)
    if ai_provider_manager and score >= CONFIDENCE_MEDIUM:
        try:
            llm_verdict = _llm_verify(
                name, actual_title, requested_role,
                company_name, evidence_summary, ai_provider_manager,
            )
            if llm_verdict == "confirmed":
                score  = min(score + 5, 100.0)
                reason += "; LLM pass confirmed"
                if score >= CONFIDENCE_HIGH:
                    status = "verified"
            elif llm_verdict == "rejected":
                score  = max(score - 20, 0.0)
                reason += "; LLM pass raised doubt"
                # Downgrade status if score dropped below threshold
                if score < CONFIDENCE_MEDIUM:
                    status = "rejected"
                else:
                    status = "needs_review"
        except Exception as exc:
            logger.debug("LLM verification skipped: %s", exc)

    # Recompute level after any LLM adjustments
    if not source_urls or not name or not actual_title:
        status = "rejected"
    else:
        independent = corroborated(name, company_name, actual_title, source_urls, snippets)
        if not independent or sim < 0.7 or status != "verified":
            status = "needs_review"
            if not independent:
                reason += "; independent confirmation missing"
                score = min(score, CONFIDENCE_HIGH - 1)
    if score >= CONFIDENCE_HIGH:
        level = "High"
    elif score >= CONFIDENCE_MEDIUM:
        level = "Medium"
    else:
        level = "Low"

    return {
        "status":           status,
        "confidence_score": round(score, 1),
        "confidence_level": level,
        "confidence_reason": reason,
        "evidence_summary": evidence_summary,
    }


def _llm_verify(
    name: str,
    actual_title: str,
    requested_role: str,
    company_name: str,
    evidence: str,
    ai_provider_manager,
) -> str:
    """Returns 'confirmed', 'rejected', or 'uncertain'."""
    prompt = (
        f"Based on the evidence below, is '{name}' currently holding a role matching "
        f"'{requested_role}' at '{company_name}'? Their listed title is '{actual_title}'.\n"
        f"Evidence: {evidence[:500]}\n\n"
        "Reply with ONLY one word: confirmed, rejected, or uncertain."
    )
    response, _ = ai_provider_manager.complete(
        prompt,
        system="You are a strict professional data verifier. Answer with one word only.",
    )
    lower = response.strip().lower()
    if lower == "confirmed":
        return "confirmed"
    if "reject" in lower:
        return "rejected"
    return "uncertain"

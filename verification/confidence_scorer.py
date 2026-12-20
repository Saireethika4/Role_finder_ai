"""
Confidence scoring for role-person matches.
Pure Python logic — no LLM calls for simple comparisons.
"""
from __future__ import annotations

import re
from config.settings import CONFIDENCE_HIGH, CONFIDENCE_MEDIUM


# ── Role synonym map ───────────────────────────────────────────────────────────

ROLE_SYNONYMS: dict[str, list[str]] = {
    "ceo": ["chief executive officer", "ceo", "managing director", "md", "president & ceo",
             "group ceo", "executive director"],
    "cto": ["chief technology officer", "cto", "chief technical officer", "vp engineering",
             "head of engineering", "head of technology", "director of engineering"],
    "cfo": ["chief financial officer", "cfo", "chief finance officer", "head of finance",
             "finance director", "vp finance"],
    "coo": ["chief operating officer", "coo", "head of operations", "vp operations"],
    "head of hr": ["head of hr", "head of human resources", "chief hr officer", "chro",
                    "vp hr", "vp human resources", "director hr", "director human resources",
                    "hr director", "senior director hr"],
    "hr manager": ["hr manager", "human resources manager", "senior hr manager",
                    "hr business partner", "people manager", "talent manager",
                    "manager human resources", "manager hr"],
    "marketing director": ["marketing director", "director of marketing", "chief marketing officer",
                             "cmo", "head of marketing", "vp marketing", "marketing head"],
}


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip())


def _role_key(role: str) -> str:
    n = _normalise(role)
    for key in ROLE_SYNONYMS:
        if key in n or n in key:
            return key
    return n


def title_similarity(requested_role: str, actual_title: str) -> float:
    """
    Return a 0–1 similarity score between the requested role and actual title.
    """
    if not actual_title:
        return 0.0

    from agent.job_planner import title_pattern
    if title_pattern(requested_role).fullmatch(actual_title.strip()):
        return 1.0
    r_key = _role_key(requested_role)
    a_norm = _normalise(actual_title)

    # Exact match after normalisation
    if r_key == a_norm or r_norm(requested_role) == a_norm:
        return 1.0

    # Check synonyms
    synonyms = ROLE_SYNONYMS.get(r_key, [r_norm(requested_role)])
    for syn in synonyms:
        if syn in a_norm or a_norm in syn:
            return 0.9

    # Word-level overlap
    r_words = set(_normalise(requested_role).split())
    a_words = set(a_norm.split())
    overlap = len(r_words & a_words)
    if overlap and max(len(r_words), len(a_words)):
        score = overlap / max(len(r_words), len(a_words))
        return round(score, 2)

    return 0.0


def r_norm(role: str) -> str:
    return _normalise(role)


def source_reliability(url: str) -> float:
    """Score the reliability of a source URL."""
    lower = url.lower()
    if "linkedin.com" in lower:
        return 0.85
    if any(d in lower for d in ["infosys.com", "zoho.com", "swiggy.com", "tcs.com", "wipro.com"]):
        return 0.90
    if any(d in lower for d in [".gov", ".edu", ".org"]):
        return 0.75
    if any(d in lower for d in ["reuters.com", "bloomberg.com", "business-standard.com",
                                  "economictimes.com", "livemint.com", "thehindu.com",
                                  "ndtv.com", "moneycontrol.com", "forbes.com"]):
        return 0.80
    return 0.50


def compute_confidence(
    name: str,
    actual_title: str,
    requested_role: str,
    company_name: str,
    source_urls: list[str],
    snippet_mentions_company: bool,
    snippet_mentions_name: bool,
    source_count: int,
) -> tuple[float, str, str]:
    """
    Return (score 0–100, level, reason).
    """
    score = 0.0
    reasons: list[str] = []

    # Name present
    if name and len(name.strip()) > 3:
        score += 10
        reasons.append("name found")

    # Title similarity
    sim = title_similarity(requested_role, actual_title)
    title_points = round(sim * 30, 1)
    score += title_points
    if sim >= 0.9:
        reasons.append("title is an exact/synonym match")
    elif sim >= 0.5:
        reasons.append(f"title partially matches ({sim:.0%})")
    else:
        reasons.append("title weakly matches")

    # Company mentioned
    if snippet_mentions_company:
        score += 20
        reasons.append("company name in evidence")

    # Person name in evidence
    if snippet_mentions_name:
        score += 10
        reasons.append("person name in evidence")

    # Source reliability
    max_reliability = max((source_reliability(u) for u in source_urls), default=0.0)
    reliability_points = round(max_reliability * 20, 1)
    score += reliability_points
    reasons.append(f"best source reliability {max_reliability:.0%}")

    # Second independent source bonus
    if source_count >= 2:
        score += 10
        reasons.append("2+ independent sources")
    else:
        score = max(score - 5, 0)
        reasons.append("only 1 source (confidence reduced)")

    score = min(round(score, 1), 100.0)

    if score >= CONFIDENCE_HIGH:
        level = "High"
    elif score >= CONFIDENCE_MEDIUM:
        level = "Medium"
    else:
        level = "Low"

    return score, level, "; ".join(reasons)

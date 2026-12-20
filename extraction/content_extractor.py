"""
Extracts candidate information from raw page text and search snippets.

Identifies: names, job titles, LinkedIn URLs, company associations.
Uses regex + sentence-window logic. No LLM calls here (kept deterministic).

Key design decision: LinkedIn URLs are associated with the *closest* name
in the same passage, not simply the first URL in the document.
"""
from __future__ import annotations

import re
import logging
from agent.job_planner import company_label, phrase, title_pattern
from typing import Optional

logger = logging.getLogger(__name__)

# ── Compiled patterns ──────────────────────────────────────────────────────────

LINKEDIN_RE = re.compile(
    r"https?://(?:www\.)?linkedin\.com/in/([\w\-]{3,100})/?",
    re.IGNORECASE,
)

# Two-to-four capitalised words, each 2–25 chars. Excludes common false positives.
NAME_RE = re.compile(
    r"\b([A-Z][a-z]{1,24}(?:\s(?:van\s|de\s|da\s)?[A-Z][a-z]{1,24}){1,3})\b"
)

# Common false-positive names to discard
_STOPWORDS: set[str] = {
    "Chief Executive", "Vice President", "Head Of", "Managing Director",
    "Human Resources", "Chief Financial", "Chief Technology", "Chief Operating",
    "Marketing Director", "Chief Marketing", "Board Of", "United States",
    "New York", "San Francisco", "New Delhi", "United Kingdom",
    "About Us", "Our Team", "Contact Us", "Privacy Policy", "Terms Of",
    "Infosys Limited", "Zoho Corporation", "Swiggy India", "Wipro Limited",
}

TITLE_KEYWORDS: list[str] = [
    "chief executive officer", "ceo",
    "chief technology officer", "cto",
    "chief financial officer", "cfo",
    "chief operating officer", "coo",
    "chief marketing officer", "cmo",
    "chief hr officer", "chro",
    "head of hr", "head of human resources",
    "hr director", "hr manager", "hr head",
    "human resources manager",
    "vp ", "vice president",
    "head of ", "director of ", "director,",
    "marketing director",
    "managing director",
    "president",
    "founder", "co-founder",
    "general manager",
]


# ── Public API ─────────────────────────────────────────────────────────────────

def extract_linkedin_urls(text: str) -> list[str]:
    """Return deduplicated LinkedIn profile URLs found in *text*."""
    return list(dict.fromkeys(
        f"https://linkedin.com/in/{m.group(1)}"
        for m in LINKEDIN_RE.finditer(text)
    ))


def extract_candidate_info(text: str, company: str, role: str) -> list[dict]:
    """
    Parse *text* for people matching *role* at *company*.
    Returns a list of candidate dicts:
      {name, title, linkedin_url, snippet}

    LinkedIn URLs are associated with the nearest name in the same window,
    not just the first URL in the document.
    """
    if not text:
        return []

    candidates: list[dict] = []
    company = company_label(company)
    company_lower = company.lower()
    company_first = company_lower.split()[0] if company_lower else ""

    # Split into overlapping windows of ~3 sentences for context
    sentences = re.split(r"(?<=[.!?\n])\s+", text)
    windows   = _make_windows(sentences, size=3)

    seen_names: set[str] = set()

    role_pattern = title_pattern(role)
    employer = re.compile(phrase(company), re.I)

    for window in windows:
        window_lower = window.lower()

        # Window must mention the company to be relevant
        has_company = (
            company_lower in window_lower
            or (len(company_first) > 3 and company_first in window_lower)
        )
        if not has_company and not employer.search(window):
            continue

        # Find all names in this window
        name_matches = list(NAME_RE.finditer(window))
        # Find all LinkedIn URLs in this window
        linkedin_matches = list(LINKEDIN_RE.finditer(window))

        titles = list(role_pattern.finditer(window))
        for nm in name_matches:
            name = nm.group(0).strip()
            name_key = name.lower()

            # Skip stopwords and duplicates
            if name in _STOPWORDS or name_key in seen_names:
                continue
            # Must have at least 2 words
            if len(name.split()) < 2:
                continue

            if company_first in name_key.split() or role_pattern.search(name):
                continue
            if any(word in name_key.split() for word in ("chief", "officer", "director", "president", "chairman")):
                continue
            # Require a nearby role in the same sentence as the name.
            def gap(match):
                return window[min(nm.end(), match.end()):max(nm.start(), match.start())]

            nearby = [m for m in titles if len(gap(m)) <= 55
                      and not re.search(r"[.!?\n]|(?:former|previous|ex-)\s*$", gap(m), re.I)
                      and not NAME_RE.search(gap(m))
                      and not re.search(r"\b(?:former|previous|ex)[ -]+$", window[:m.start()], re.I)]
            if not nearby:
                continue
            context = window[max(0, nm.start()-130):nm.end()+160]
            if not employer.search(context):
                continue
            if re.search(r"\b(?:former|previous|ex)[ -]+$", window[:nm.start()], re.I):
                continue
            seen_names.add(name_key)

            # Find the closest LinkedIn URL to this name
            linkedin_url = _closest_linkedin(nm.start(), linkedin_matches)

            # Extract the best title from this window
            title = min(nearby, key=lambda m: len(gap(m))).group()

            # Build a focused snippet (±200 chars around the name)
            snip_start = max(0, nm.start() - 100)
            snip_end   = min(len(window), nm.end() + 200)
            snippet    = window[snip_start:snip_end].strip()

            candidates.append({
                "name":         name,
                "title":        title,
                "linkedin_url": linkedin_url,
                "snippet":      snippet[:400],
            })

    return candidates


def extract_from_snippet(snippet: str, url: str, company: str, role: str) -> list[dict]:
    """
    Extract from a short search-result snippet.
    If a LinkedIn URL appears in the result *url*, attach it to every candidate found.
    """
    results = extract_candidate_info(snippet, company, role)
    # If the source URL itself is a LinkedIn profile, attach it
    if "linkedin.com/in/" in url.lower():
        for c in results:
            if not c["linkedin_url"]:
                # Normalise to canonical form
                m = LINKEDIN_RE.search(url)
                if m:
                    c["linkedin_url"] = f"https://linkedin.com/in/{m.group(1)}"
    return results


# ── Helpers ────────────────────────────────────────────────────────────────────

def _make_windows(sentences: list[str], size: int = 3) -> list[str]:
    """Slide a window of *size* sentences across the list."""
    if len(sentences) <= size:
        return [" ".join(sentences)]
    return [
        " ".join(sentences[i : i + size])
        for i in range(len(sentences) - size + 1)
    ]


def _closest_linkedin(name_pos: int, linkedin_matches: list) -> str:
    """Return the LinkedIn URL whose position in the window is closest to *name_pos*."""
    if not linkedin_matches:
        return ""
    best = min(linkedin_matches, key=lambda m: abs(m.start() - name_pos))
    # Only use it if within 500 chars of the name
    if abs(best.start() - name_pos) > 500:
        return ""
    return f"https://linkedin.com/in/{best.group(1)}"


def _extract_title_near_name(text: str, name_start: int, name_end: int) -> str:
    """Find the job title phrase nearest to the person's name."""
    lower = text.lower()
    best_kw  = ""
    best_dist = 9999

    for kw in TITLE_KEYWORDS:
        idx = lower.find(kw)
        while idx != -1:
            # Distance to nearest edge of the name span
            dist = min(abs(idx - name_end), abs(idx + len(kw) - name_start))
            if dist < best_dist:
                best_dist = dist
                # Grab the full phrase: up to 60 chars from keyword start
                phrase = text[idx : idx + 60].split("\n")[0].strip()
                best_kw = phrase
            idx = lower.find(kw, idx + 1)

    return best_kw


def indexed_profile(headline, snippet, url, company, role):
    """Read the published heading of a public search hit without fetching LinkedIn."""
    from verification.evidence import profile
    link = profile(url)
    if not link:
        return []
    parts = re.split(r"\s+[-??|?]\s+", headline.strip(), maxsplit=1)
    name = parts[0].strip()
    words = name.split()
    if not (2 <= len(words) <= 5) or any(
            not re.fullmatch(r"[^\W\d_]+(?:['?\-][^\W\d_]+)*\.?", word) for word in words):
        return []
    employer = re.compile(phrase(company_label(company)), re.I)
    titles = title_pattern(role)
    if employer.search(name) or titles.search(name) or name in _STOPWORDS:
        return []
    detail = parts[1] if len(parts) > 1 else ""
    if re.search(r"\b(former|previously|retired|ex[- ])", detail, re.I) and titles.search(detail):
        return []
    contexts = [detail] + re.split(r"(?<=[.!?])\s+|[?\n]", snippet or "")
    for context in contexts:
        if re.search(r"\b(former|previously|retired|past|ex[- ])", context, re.I):
            continue
        title = titles.search(context)
        org = employer.search(context)
        if not title or not org or abs(title.start()-org.start()) > 100:
            continue
        if title.start() < org.start():
            gap = context[title.end():org.start()]
            if re.search(r"\bat\s+\w|\b(?:previous|past|formerly)\b", gap, re.I):
                continue
        actual = title.group()
        prefix = context[:title.start()].strip()
        if re.fullmatch(r"(?:Senior|Junior|Sr\.?|Jr\.?|Regional|Global|Assistant|Deputy|Group|Lead)", prefix, re.I):
            actual = context[:title.end()].strip()
        return [dict(name=name, title=actual, linkedin_url=link,
                     snippet=(headline + ". " + (snippet or ""))[:500])]
    return []

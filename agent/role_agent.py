"""
Role Agent — executes the 12-step search workflow for one company-role task.

The agent asks the LLM which query to run next (tool-calling style),
then fetches pages, extracts candidates, and returns them for verification.
"""
from __future__ import annotations

from agent.job_planner import expand_role, company_label, phrase, title_pattern
from extraction.content_extractor import indexed_profile
import json
import logging
import re
from typing import Optional

from agent.query_generator import generate_queries
from extraction.content_extractor import extract_candidate_info, extract_from_snippet
from extraction import page_fetcher
from verification.evidence import profile, publisher
from search.search_manager import SearchManager
from config.settings import MAX_SEARCH_ATTEMPTS

logger = logging.getLogger(__name__)

# ── Prompts ────────────────────────────────────────────────────────────────────

_SYSTEM = (
    "You are a professional researcher finding people who hold specific roles at companies. "
    "You respond ONLY with valid JSON. Never fabricate information."
)

_QUERY_SELECTION = """\
Company: {company}
Role sought: {role}
Attempts used: {attempts}/{max_attempts}
Already tried queries: {tried}
Candidates found so far: {found_count}

Available queries (numbered):
{query_list}

Which query number should be run NEXT to find who holds '{role}' at '{company}'?
If none are likely to help, return -1.

Respond with ONLY valid JSON: {{"choice": <number or -1>, "reason": "<brief reason>"}}"""

_EXTRACT = """\
You are extracting a person's professional information from web content.
Company sought: {company}
Role sought: {role}

Content:
{content}

Extract the MOST RELEVANT person matching this role at this company.
If no reliable match exists, return null for name.
Return ONLY valid JSON:
{{
  "name": "<full name or null>",
  "actual_title": "<their real job title or null>",
  "linkedin_url": "<LinkedIn profile URL or null>",
  "confidence_note": "<brief reason or 'no match'>"
}}"""


class RoleAgent:
    def __init__(self, ai_manager, search_manager: SearchManager) -> None:
        self._ai     = ai_manager
        self._search = search_manager
        self._log: list[str] = []

    # ── Public interface ───────────────────────────────────────────────────────

    def run(
        self,
        company: str,
        role: str,
        role_variations: list[str],
        job_id: int,
    ) -> list[dict]:
        """Execute the agent loop. Returns a list of raw candidate dicts."""
        self._log.clear()
        self.stage = "Initializing"
        self.query = ""
        self.limit = getattr(self,"limit",MAX_SEARCH_ATTEMPTS)
        self.attempts = 0
        self.candidate_count = 0
        seen_urls = set()
        seen_hits = set()
        employer = re.compile(phrase(company_label(company)), re.I)
        titles = title_pattern(role)
        if isinstance(self._search, SearchManager):
            self._search.scope = (employer, titles)
            self._search.used_related_cache = False
        successful = False
        self._log_step(f"▶ Starting: {company} / {role}")

        queries         = generate_queries(company, role, role_variations)
        tried_queries:  list[str]  = []
        all_candidates: list[dict] = []
        attempt = 0

        while attempt < self.limit:
            if getattr(self, "cancelled", lambda: False)():
                raise InterruptedError
            query = queries[attempt] if attempt < 2 else queries[0] if attempt == 2 and all_candidates else self._select_query(
                company, role, queries, tried_queries, all_candidates, attempt
            )
            if query is None:
                self._log_step("  Agent: no more useful queries — stopping.")
                break

            self.stage = "Searching"
            self.query = query
            tried_queries.append(query)
            attempt += 1
            self.attempts = attempt
            self._log_step(f"  [{attempt}/{self.limit}] {query[:90]}")

            # ── Search ─────────────────────────────────────────────────────────
            results = self._search.search(query, max_results=10)
            successful |= getattr(self._search, "failed", False) is not True
            if not results:
                if getattr(self._search, "unrelated", False) is True:
                    self._log_step("No relevant hits. Check the full company name or try another provider.")
                self._log_step("    → 0 results.")
                continue

            self._log_step(f"    → {len(results)} result(s)")

            # ── Extract from each result ───────────────────────────────────────
            self.stage = "Extracting"
            self._log_step("Extracting candidates from public results")
            new_this_round: list[dict] = []
            for res in results:
                url     = res.get("url", "")
                if getattr(self, "cancelled", lambda: False)():
                    raise InterruptedError
                headline = res.get("title") or ""
                snippet = res.get("snippet") or ""
                hit = (url, headline, snippet)
                if not url.startswith(("http://", "https://")) or hit in seen_hits:
                    continue
                seen_hits.add(hit)
                if profile(url):
                    matches = indexed_profile(headline, snippet, url, company, role)
                    if matches:
                        for c in matches:
                            c.update(source_url=url, search_query=query)
                            new_this_round.append(c)
                    continue

                if getattr(self, "profiles_only", False):
                    continue
                # Fast: extract from snippet (no HTTP request)
                evidence = f"{res.get('title') or ''}. {snippet}"
                for c in extract_from_snippet(evidence, url, company, role):
                    c.update({"source_url": url, "search_query": query})
                    new_this_round.append(c)

                # Slower: fetch the full page
                if url in seen_urls or publisher(url) == "linkedin.com":
                    continue
                seen_urls.add(url)
                page_text = page_fetcher.fetch_page(url)
                if getattr(self, "cancelled", lambda: False)():
                    raise InterruptedError
                if page_text:
                    for c in extract_candidate_info(page_text, company, role):
                        c.update({"source_url": url, "search_query": query})
                        new_this_round.append(c)

                    # LLM extraction pass on page content
                    for c in self._llm_extract(page_text, company, role):
                        c.update({"source_url": url, "search_query": query})
                        new_this_round.append(c)

            for candidate in new_this_round:
                # Only assign the URL of the indexed profile itself. Never infer a slug.
                link = profile(candidate["source_url"])
                candidate["linkedin_url"] = link
                all_candidates.append(candidate)
            all_candidates = _dedup(all_candidates)
            self.candidate_count = len(all_candidates)
            self._log_step(f"    → Candidates so far: {len(all_candidates)}")

            if attempt == 2 and all_candidates:
                queries.insert(0, f'"{all_candidates[0]["name"]}" "{company}" "{role}" -site:linkedin.com')
            if all_candidates and all(len({publisher(u) for u in c["evidence"]}) >= 2
                                      and c["linkedin_url"] for c in all_candidates):
                break

        if not successful and self.attempts:
            raise RuntimeError("Search providers unavailable")
        if not all_candidates:
            self._log_step("✗ No candidates found.")
        else:
            self._log_step(f"✓ Done — {len(all_candidates)} unique candidate(s).")

        return all_candidates

    # ── LLM query selection ────────────────────────────────────────────────────

    def _select_query(
        self,
        company: str,
        role: str,
        queries: list[str],
        tried: list[str],
        candidates: list[dict],
        attempt: int,
    ) -> Optional[str]:
        remaining = [q for q in queries if q not in tried]
        if not remaining:
            return None

        numbered = "\n".join(f"{i+1}. {q}" for i, q in enumerate(remaining))
        prompt = _QUERY_SELECTION.format(
            company=company,
            role=role,
            attempts=attempt,
            max_attempts=self.limit,
            tried=tried[-3:] if tried else "none",
            found_count=len(candidates),
            query_list=numbered,
        )

        try:
            response, _ = self._ai.complete(prompt, system=_SYSTEM)
            data   = _parse_json(response)
            choice = int(data.get("choice", 1))
            if choice == -1:
                return remaining[0] if not candidates else None
            idx = choice - 1
            if 0 <= idx < len(remaining):
                return remaining[idx]
        except Exception as exc:
            logger.debug("Query selection LLM error (%s) — using first remaining query.", exc)

        return remaining[0]   # safe fallback

    # ── LLM extraction ─────────────────────────────────────────────────────────

    def _llm_extract(self, content: str, company: str, role: str) -> list[dict]:
        prompt = _EXTRACT.format(
            company=company,
            role=role,
            content=content[:2500],   # stay well within token limits
        )
        try:
            response, _ = self._ai.complete(prompt, system=_SYSTEM)
            data = _parse_json(response)
            name = (data.get("name") or "").strip()
            title = (data.get("actual_title") or "").strip()
            offset = content.casefold().find(name.casefold())
            passage = content[max(0, offset-120):offset+200]
            if (offset >= 0 and len(name.split()) >= 2 and title
                    and title.casefold() in passage.casefold()
                    and company.casefold() in passage.casefold()
                    and any(v.casefold() in title.casefold() for v in expand_role(role))):
                return [{
                    "name":        name,
                    "title":       data.get("actual_title") or "",
                    "linkedin_url":data.get("linkedin_url") or "",
                    "snippet":     passage,
                }]
        except Exception as exc:
            logger.debug("LLM extraction failed: %s", exc)
        return []

    @property
    def execution_log(self) -> list[str]:
        return list(self._log)

    def _log_step(self, msg: str) -> None:
        logger.info(msg)
        self._log.append(msg)
        if hasattr(self, "progress"):
            self.progress(self.attempts, msg)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _parse_json(text: str) -> dict:
    """Extract the first JSON object from an LLM response string."""
    text = text.strip()
    text = re.sub(r"```json\s*", "", text)
    text = re.sub(r"```\s*",     "", text)
    match = re.search(r"\{.*?\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return {}


def _dedup(candidates: list[dict]) -> list[dict]:
    merged = {}
    for item in candidates:
        key = " ".join(item["name"].casefold().split())
        target = merged.setdefault(key, item)
        evidence = target.setdefault("evidence", {})
        evidence.setdefault(item["source_url"], item["snippet"])
        links = {profile(url) for url in evidence if profile(url)}
        target["linkedin_url"] = next(iter(links)) if len(links) == 1 else ""
    return list(merged.values())

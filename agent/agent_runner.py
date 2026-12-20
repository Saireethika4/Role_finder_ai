"""
Agent Runner.

Orchestrates the full pipeline:
  1. Receive a list of SearchTask objects from JobPlanner.
  2. For each task, check for a fresh existing result.
  3. Run RoleAgent to discover candidates.
  4. Run the verifier on each candidate.
  5. Persist everything to the database.
  6. Emit real-time status updates via a callback.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Callable, Optional

from config.settings import MAX_SEARCH_ATTEMPTS as MAX_SEARCH_ATTEMPTS_VALUE
from agent.job_planner import SearchTask
from agent.role_agent import RoleAgent
from database.db import get_db
from database.repository import (
    get_or_create_company,
    get_or_create_role,
    get_or_create_job,
    update_job_status,
    save_person,
    save_source,
    is_fresh_result,
    record_api_usage,
)
from database.models import Person
from verification.evidence import profile
from providers.ai_provider_manager import AIProviderManager
from search.search_manager import SearchManager
from verification.verifier import verify_candidate
from verification.duplicate_checker import _normalise as normalize_name

logger = logging.getLogger(__name__)

StatusCallback = Callable[[str, str, str, str, str, int, int, str], None]
"""
Signature: (company, role, search_provider, ai_model, stage, attempt, candidates, log_line)
"""


class AgentRunner:
    def __init__(self) -> None:
        self._ai = AIProviderManager()
        self._search = SearchManager()
        self._agent = RoleAgent(self._ai, self._search)
        self._running = False
        self._stop_requested = False

    def stop(self) -> None:
        self._stop_requested = True

    def run(
        self,
        tasks: list[SearchTask],
        on_status: Optional[StatusCallback] = None,
    ) -> dict:
        """
        Process all tasks sequentially.
        Returns a summary dict.
        """
        self._running = True
        failures = 0
        total = len(tasks)
        completed = 0
        not_found = 0
        total_people = 0

        for task in tasks:
            if self._stop_requested:
                logger.info("Stop requested — halting agent.")
                break

            try:
                result = self._process_task(task, on_status)
            except Exception as exc:
                stopped = isinstance(exc, InterruptedError)
                with get_db() as db:
                    job = get_or_create_job(db, get_or_create_company(db, task.company),
                                            get_or_create_role(db, task.requested_role))
                    update_job_status(db, job.id, "stopped" if stopped else "error")
                if stopped:
                    break
                logger.exception("Task failed")
                failures += 1
                self._emit(on_status, task.company, task.requested_role, "Error",
                           log_line=(f"{task.company} / {task.requested_role}: search unavailable or unrelated pages only. "
                                     "Try the full trading name and check API Usage.")
                                     if str(exc) == "Search providers unavailable" else type(exc).__name__)
                continue
            finally:
                for manager in (self._ai, self._search):
                    events = getattr(manager, "events", None)
                    if isinstance(events, list) and events:
                        with get_db() as db:
                            for event in events:
                                record_api_usage(db, *event)
                        events.clear()
            completed += 1
            if result == "not_found":
                not_found += 1
            elif isinstance(result, int):
                total_people += result

        self._running = False
        return {
            "failed": failures,
            "total_tasks": total,
            "completed": completed,
            "not_found": not_found,
            "people_found": total_people,
        }

    def _emit(
        self,
        on_status: Optional[StatusCallback],
        company: str,
        role: str,
        stage: str,
        attempt: int = 0,
        candidates: int = 0,
        log_line: str = "",
    ) -> None:
        if on_status:
            on_status(
                company, role,
                self._search.active_provider,
                self._ai.active_model_name,
                stage, attempt, candidates, log_line,
            )

    def _process_task(
        self,
        task: SearchTask,
        on_status: Optional[StatusCallback],
    ) -> int | str:
        company = task.company
        role = task.requested_role

        self._emit(on_status, company, role, "Initialising")
        logger.info("Processing: %s / %s", company, role)

        with get_db() as db:
            company_obj = get_or_create_company(db, company)
            role_obj = get_or_create_role(db, role)
            job = get_or_create_job(db, company_obj, role_obj)

            # Skip if already done and fresh
            self.current_job_id = job.id
            if job.status == "done" and not getattr(self,"fresh",False):
                existing = [p for p in job.people
                            if not p.is_duplicate and p.verification_status not in ("rejected", "not_found") and is_fresh_result(p)]
                if existing:
                    self._emit(on_status, company, role, "Skipped (cached)", 0, len(existing), "Using cached result")
                    return len(existing)

            job_id = job.id
            update_job_status(db, job.id, "running", attempts=0,
                              ai_provider=self._ai.active_provider_name,
                              search_provider=self._search.active_provider)

        # ── Run agent ──────────────────────────────────────────────────────────
        self._emit(on_status, company, role, "Searching", 0, 0)
        self._agent.cancelled = lambda: self._stop_requested
        self._agent.progress = lambda attempt, msg: self._emit(on_status, company, role, self._agent.stage, attempt, self._agent.candidate_count, msg)
        raw_candidates = self._agent.run(company, role, task.role_variations, job_id=job_id)
        if self._stop_requested:
            raise InterruptedError

        if not raw_candidates:
            with get_db() as db:
                company_obj = get_or_create_company(db, company)
                role_obj = get_or_create_role(db, role)
                job = get_or_create_job(db, company_obj, role_obj)
                update_job_status(db, job.id, "not_found",
                                  attempts=self._agent.attempts)
            self._emit(on_status, company, role, "Not Found", self._agent.attempts, 0)
            return "not_found"

        # ── Verify and persist ─────────────────────────────────────────────────
        saved = 0
        self._emit(on_status, company, role, "Verifying", 0, len(raw_candidates))

        with get_db() as db:
            company_obj = get_or_create_company(db, company)
            role_obj = get_or_create_role(db, role)
            job = get_or_create_job(db, company_obj, role_obj)

            other_names = {
                normalize_name(name) for (name,) in db.query(Person.name).filter(
                    Person.company_id == company_obj.id, Person.job_id != job.id,
                    Person.is_duplicate.is_(False))
            }
            by_name = {p.name.casefold(): p for p in job.people if not p.is_duplicate}
            for cand in raw_candidates:
                name = (cand.get("name") or "").strip()
                if not name or len(name) < 3:
                    continue

                actual_title = cand.get("title") or cand.get("actual_title") or ""
                linkedin_url = cand.get("linkedin_url") or ""
                source_url = cand.get("source_url") or ""
                snippet = cand.get("snippet") or ""

                evidence = cand.get("evidence") or {source_url: snippet}
                source_urls = list(evidence)
                if self._stop_requested:
                    raise InterruptedError
                vresult = verify_candidate(
                    name=name,
                    actual_title=actual_title,
                    requested_role=role,
                    company_name=company,
                    source_urls=source_urls,
                    snippets=list(evidence.values()),
                    ai_provider_manager=self._ai,
                )

                if vresult["confidence_score"] < getattr(self, "threshold", 0):
                    vresult["status"] = "needs_review"
                    vresult["confidence_reason"] += "; below selected threshold"
                if self._stop_requested:
                    raise InterruptedError
                if normalize_name(name) in other_names:
                    vresult["status"] = "needs_review"
                    vresult["confidence_reason"] += "; name already found for another role"
                if len({profile(url) for url in source_urls if profile(url)}) > 1:
                    vresult["status"] = "needs_review"
                    vresult["confidence_reason"] += "; ambiguous public profiles"
                # Duplicate check
                existing = by_name.get(name.casefold())
                if existing and existing.reviews:
                    saved += int(existing.verification_status not in ("rejected", "not_found"))
                    continue

                person_data = {
                    "job_id": job.id,
                    "company_id": company_obj.id,
                    "name": name,
                    "actual_title": actual_title,
                    "linkedin_url": linkedin_url,
                    "requested_role": role,
                    "company_name": company,
                    "confidence_score": vresult["confidence_score"],
                    "confidence_level": vresult["confidence_level"],
                    "confidence_reason": vresult["confidence_reason"],
                    "verification_status": vresult["status"],
                    "evidence_summary": vresult["evidence_summary"],
                    "source_urls": source_urls,
                    "ai_provider": self._ai.active_provider_name,
                    "search_provider": self._search.active_provider,
                }
                if existing:
                    person = existing
                    for key, value in person_data.items():
                        setattr(person, key, value)
                    person.checked_date = datetime.now(timezone.utc)
                    for old in person.sources:
                        db.delete(old)
                else:
                    person = save_person(db, person_data)
                for url, excerpt in evidence.items():
                    save_source(db, person.id, url, snippet=excerpt[:500], source_type=_classify_source(url))
                saved += 1
            update_job_status(db, job.id, "done" if saved else "not_found",
                              attempts=self._agent.attempts, ai_provider=self._ai.active_provider_name,
                              search_provider=self._search.active_provider)
        if not saved:
            self._emit(on_status, company, role, "Not Found")
            return "not_found"
        self._emit(on_status, company, role, "Done", 0, saved, f"Saved {saved} candidate(s)")
        return saved


def _classify_source(url: str) -> str:
    lower = url.lower()
    if "linkedin.com" in lower:
        return "linkedin"
    if any(d in lower for d in ["infosys.com", "zoho.com", "swiggy.com", "tcs.com", "wipro.com"]):
        return "company_website"
    if any(d in lower for d in ["reuters", "bloomberg", "economictimes", "business-standard",
                                  "livemint", "forbes", "ndtv"]):
        return "news"
    return "other"

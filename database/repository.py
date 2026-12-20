"""
Data-access layer: all database read/write operations live here.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
from sqlalchemy.orm import Session, joinedload

from database.models import Company, Role, SearchJob, Person, Source, Review, APIUsage
from config.settings import RESULT_FRESHNESS_DAYS


# ── Company ────────────────────────────────────────────────────────────────────

def get_or_create_company(db: Session, name: str) -> Company:
    normalized = name.strip().lower()
    obj = db.query(Company).filter_by(normalized_name=normalized).first()
    if not obj:
        obj = Company(name=name.strip(), normalized_name=normalized)
        db.add(obj)
        db.flush()
    return obj


def list_companies(db: Session) -> list[Company]:
    return db.query(Company).all()


# ── Role ───────────────────────────────────────────────────────────────────────

def get_or_create_role(db: Session, requested_role: str) -> Role:
    normalized = requested_role.strip().lower()
    obj = db.query(Role).filter_by(normalized_role=normalized).first()
    if not obj:
        obj = Role(requested_role=requested_role.strip(), normalized_role=normalized)
        db.add(obj)
        db.flush()
    return obj


def list_roles(db: Session) -> list[Role]:
    return db.query(Role).all()


# ── SearchJob ──────────────────────────────────────────────────────────────────

def get_or_create_job(db: Session, company: Company, role: Role) -> SearchJob:
    obj = (
        db.query(SearchJob)
        .filter_by(company_id=company.id, role_id=role.id)
        .first()
    )
    if not obj:
        obj = SearchJob(company_id=company.id, role_id=role.id)
        db.add(obj)
        db.flush()
    return obj


def update_job_status(
    db: Session,
    job_id: int,
    status: str,
    attempts: Optional[int] = None,
    ai_provider: Optional[str] = None,
    search_provider: Optional[str] = None,
) -> None:
    job = db.query(SearchJob).filter_by(id=job_id).first()
    if job:
        job.status = status
        job.updated_at = datetime.now(timezone.utc)
        if attempts is not None:
            job.attempts = attempts
        if ai_provider:
            job.ai_provider = ai_provider
        if search_provider:
            job.search_provider = search_provider


def list_jobs(db: Session) -> list[SearchJob]:
    return db.query(SearchJob).options(joinedload(SearchJob.company), joinedload(SearchJob.role)).all()


def get_job(db: Session, job_id: int) -> Optional[SearchJob]:
    return db.query(SearchJob).filter_by(id=job_id).first()


# ── Person ─────────────────────────────────────────────────────────────────────

def save_person(db: Session, data: dict) -> Person:
    person = Person(
        job_id=data["job_id"],
        company_id=data["company_id"],
        name=data["name"],
        actual_title=data.get("actual_title", ""),
        linkedin_url=data.get("linkedin_url", ""),
        requested_role=data.get("requested_role", ""),
        company_name=data.get("company_name", ""),
        confidence_score=data.get("confidence_score", 0.0),
        confidence_level=data.get("confidence_level", "Low"),
        confidence_reason=data.get("confidence_reason", ""),
        verification_status=data.get("verification_status", "pending"),
        evidence_summary=data.get("evidence_summary", ""),
        source_urls=data.get("source_urls", []),
        ai_provider=data.get("ai_provider", ""),
        search_provider=data.get("search_provider", ""),
        checked_date=datetime.now(timezone.utc),
    )
    db.add(person)
    db.flush()
    return person


def list_people(db: Session) -> list[Person]:
    return db.query(Person).filter_by(is_duplicate=False).all()


def get_person(db: Session, person_id: int) -> Optional[Person]:
    return db.query(Person).filter_by(id=person_id).first()


def update_person_review(
    db: Session,
    person_id: int,
    action: str,
    note: str = "",
    new_status: Optional[str] = None,
) -> None:
    person = db.query(Person).filter_by(id=person_id).first()
    if person:
        if new_status:
            person.verification_status = new_status
        if action == "not_found":
            db.flush()
            if not any(p.verification_status not in ("not_found", "rejected") and not p.is_duplicate
                       for p in person.job.people):
                person.job.status = "not_found"
        if note:
            person.reviewer_note = note
        review = Review(person_id=person_id, action=action, note=note)
        db.add(review)


def is_fresh_result(person: Person) -> bool:
    cutoff = datetime.now(timezone.utc) - timedelta(days=RESULT_FRESHNESS_DAYS)
    # Handle naive datetimes stored by older code
    checked = person.checked_date
    if checked is None:
        return False
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=timezone.utc)
    return checked >= cutoff


# ── Source ─────────────────────────────────────────────────────────────────────

def save_source(db: Session, person_id: int, url: str, title: str = "",
                snippet: str = "", source_type: str = "other",
                reliability_score: float = 0.5) -> Source:
    src = Source(
        person_id=person_id,
        url=url,
        title=title,
        snippet=snippet,
        source_type=source_type,
        reliability_score=reliability_score,
    )
    db.add(src)
    db.flush()
    return src


# ── APIUsage ───────────────────────────────────────────────────────────────────

def record_api_usage(
    db: Session,
    provider_type: str,
    provider_name: str,
    model_name: str = "",
    success: bool = True,
    rate_limited: bool = False,
) -> None:
    obj = (
        db.query(APIUsage)
        .filter_by(provider_type=provider_type, provider_name=provider_name)
        .first()
    )
    if not obj:
        obj = APIUsage(
            provider_type=provider_type,
            provider_name=provider_name,
            model_name=model_name,
        )
        db.add(obj)
        db.flush()

    obj.requests_made = (obj.requests_made or 0) + 1
    if success:
        obj.successful_requests = (obj.successful_requests or 0) + 1
    else:
        obj.failed_requests = (obj.failed_requests or 0) + 1
    if rate_limited:
        obj.rate_limit_errors = (obj.rate_limit_errors or 0) + 1
    obj.last_used = datetime.now(timezone.utc)
    obj.updated_at = datetime.now(timezone.utc)


def list_api_usage(db: Session) -> list[APIUsage]:
    return db.query(APIUsage).all()


# ── Dashboard stats ────────────────────────────────────────────────────────────

def get_dashboard_stats(db: Session) -> dict:
    total_companies = db.query(Company).count()
    total_roles = db.query(Role).count()
    total_jobs = db.query(SearchJob).count()
    total_people = db.query(Person).filter_by(is_duplicate=False).count()
    verified = db.query(Person).filter_by(verification_status="verified", is_duplicate=False).count()
    pending = db.query(Person).filter(Person.verification_status.in_(["pending","needs_review"]), Person.is_duplicate.is_(False)).count()
    not_found = db.query(SearchJob).filter_by(status="not_found").count()
    done = db.query(SearchJob).filter_by(status="done").count()

    coverage = round((done / total_jobs * 100), 1) if total_jobs else 0.0

    return {
        "total_companies": total_companies,
        "total_roles": total_roles,
        "total_searches": total_jobs,
        "identified_people": total_people,
        "verified_matches": verified,
        "pending_reviews": pending,
        "not_found": not_found,
        "coverage_pct": coverage,
    }

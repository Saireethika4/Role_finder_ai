"""
Detects duplicate person records in the database.
Two records are duplicates when they share the same normalised name + company.
"""
from __future__ import annotations

import re
from sqlalchemy.orm import Session
from database.models import Person


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip())


def is_duplicate(db: Session, name: str, company_name: str, job_id: int) -> bool:
    """
    Return True if a non-duplicate Person with the same name + company already exists
    for a *different* job_id.
    """
    n_name = _normalise(name)
    n_company = _normalise(company_name)

    existing = (
        db.query(Person)
        .filter(Person.is_duplicate == False)
        .all()
    )
    for p in existing:
        if (
            _normalise(p.name) == n_name
            and _normalise(p.company_name or "") == n_company
            and p.job_id != job_id
        ):
            return True
    return False


def mark_duplicates(db: Session) -> int:
    """
    Scan all persons and mark later records as duplicates.
    Returns the number of records marked.
    """
    seen: dict[str, int] = {}  # key → first person id
    count = 0
    for p in db.query(Person).order_by(Person.id).all():
        key = f"{_normalise(p.name)}|{_normalise(p.company_name or '')}"
        if key in seen:
            p.is_duplicate = True
            count += 1
        else:
            seen[key] = p.id
    return count

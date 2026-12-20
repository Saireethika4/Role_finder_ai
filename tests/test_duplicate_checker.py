"""
Unit tests for the duplicate checker.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.models import Base, Person, SearchJob, Company, Role
from verification.duplicate_checker import is_duplicate, mark_duplicates


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def _add_person(session, name, company_name, job_id=1, company_id=1) -> Person:
    p = Person(
        job_id=job_id,
        company_id=company_id,
        name=name,
        company_name=company_name,
        requested_role="CEO",
        actual_title="CEO",
    )
    session.add(p)
    session.flush()
    return p


def _make_job_company_role(session) -> tuple:
    c = Company(name="Test Co", normalized_name="test co")
    r = Role(requested_role="CEO", normalized_role="ceo")
    session.add_all([c, r])
    session.flush()
    j = SearchJob(company_id=c.id, role_id=r.id)
    session.add(j)
    session.flush()
    return c, r, j


class TestIsDuplicate:
    def test_no_duplicate_first_entry(self, db_session):
        c, r, j = _make_job_company_role(db_session)
        p = _add_person(db_session, "Alice Smith", "Test Co", job_id=j.id, company_id=c.id)
        db_session.commit()
        # Same job_id — not a cross-job duplicate
        result = is_duplicate(db_session, "Alice Smith", "Test Co", job_id=j.id)
        assert result is False

    def test_duplicate_different_job(self, db_session):
        c, r, j = _make_job_company_role(db_session)
        # Add a second job
        j2 = SearchJob(company_id=c.id, role_id=r.id)
        db_session.add(j2)
        db_session.flush()

        p = _add_person(db_session, "Bob Jones", "Test Co", job_id=j.id, company_id=c.id)
        db_session.commit()

        result = is_duplicate(db_session, "Bob Jones", "Test Co", job_id=j2.id)
        assert result is True

    def test_case_insensitive(self, db_session):
        c, r, j = _make_job_company_role(db_session)
        j2 = SearchJob(company_id=c.id, role_id=r.id)
        db_session.add(j2)
        db_session.flush()

        _add_person(db_session, "Carol White", "Test Co", job_id=j.id, company_id=c.id)
        db_session.commit()

        result = is_duplicate(db_session, "carol white", "test co", job_id=j2.id)
        assert result is True


class TestMarkDuplicates:
    def test_marks_later_records(self, db_session):
        c, r, j = _make_job_company_role(db_session)
        p1 = _add_person(db_session, "Dave Lee", "Test Co", job_id=j.id, company_id=c.id)
        p2 = _add_person(db_session, "Dave Lee", "Test Co", job_id=j.id, company_id=c.id)
        db_session.commit()

        count = mark_duplicates(db_session)
        db_session.commit()

        assert count == 1
        db_session.refresh(p1)
        db_session.refresh(p2)
        assert p1.is_duplicate is False
        assert p2.is_duplicate is True

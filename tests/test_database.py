"""
Unit tests for database repository operations.
Uses a fresh in-memory SQLite database per test.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.models import Base
from database.repository import (
    get_or_create_company,
    get_or_create_role,
    get_or_create_job,
    save_person,
    get_dashboard_stats,
    record_api_usage,
    list_api_usage,
    update_job_status,
)


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


class TestCompanyRepo:
    def test_create_company(self, db_session):
        c = get_or_create_company(db_session, "Infosys")
        db_session.commit()
        assert c.id is not None
        assert c.name == "Infosys"

    def test_get_existing_company(self, db_session):
        c1 = get_or_create_company(db_session, "Zoho")
        db_session.commit()
        c2 = get_or_create_company(db_session, "ZOHO")
        assert c1.id == c2.id


class TestJobRepo:
    def test_create_job(self, db_session):
        company = get_or_create_company(db_session, "TCS")
        role = get_or_create_role(db_session, "CTO")
        job = get_or_create_job(db_session, company, role)
        db_session.commit()
        assert job.id is not None
        assert job.status == "pending"

    def test_update_job_status(self, db_session):
        company = get_or_create_company(db_session, "Wipro")
        role = get_or_create_role(db_session, "CEO")
        job = get_or_create_job(db_session, company, role)
        db_session.commit()

        update_job_status(db_session, job.id, "done", attempts=3)
        db_session.commit()

        from database.models import SearchJob
        updated = db_session.query(SearchJob).filter_by(id=job.id).first()
        assert updated.status == "done"
        assert updated.attempts == 3


class TestPersonRepo:
    def test_save_person(self, db_session):
        company = get_or_create_company(db_session, "Swiggy")
        role = get_or_create_role(db_session, "CFO")
        job = get_or_create_job(db_session, company, role)
        db_session.commit()

        person = save_person(db_session, {
            "job_id": job.id,
            "company_id": company.id,
            "name": "Rahul Mehra",
            "actual_title": "Chief Financial Officer",
            "linkedin_url": "",
            "requested_role": "CFO",
            "company_name": "Swiggy",
            "confidence_score": 75.0,
            "confidence_level": "Medium",
            "confidence_reason": "test",
            "verification_status": "pending",
            "evidence_summary": "",
        })
        db_session.commit()
        assert person.id is not None
        assert person.name == "Rahul Mehra"


class TestDashboardStats:
    def test_empty_stats(self, db_session):
        stats = get_dashboard_stats(db_session)
        assert stats["total_companies"] == 0
        assert stats["coverage_pct"] == 0.0

    def test_stats_after_insert(self, db_session):
        company = get_or_create_company(db_session, "Infosys")
        role = get_or_create_role(db_session, "CEO")
        job = get_or_create_job(db_session, company, role)
        update_job_status(db_session, job.id, "done")
        db_session.commit()

        stats = get_dashboard_stats(db_session)
        assert stats["total_companies"] == 1
        assert stats["total_roles"] == 1
        assert stats["coverage_pct"] > 0


class TestAPIUsage:
    def test_record_and_list(self, db_session):
        record_api_usage(db_session, "ai", "gemini", "gemini-1.5-flash", success=True)
        db_session.commit()
        records = list_api_usage(db_session)
        assert len(records) == 1
        assert records[0].requests_made == 1
        assert records[0].successful_requests == 1

    def test_accumulates(self, db_session):
        record_api_usage(db_session, "ai", "gemini", success=True)
        record_api_usage(db_session, "ai", "gemini", success=False, rate_limited=True)
        db_session.commit()
        records = list_api_usage(db_session)
        assert records[0].requests_made == 2
        assert records[0].rate_limit_errors == 1

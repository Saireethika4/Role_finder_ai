"""
SQLAlchemy ORM models for Role Finder AI.
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Text, DateTime,
    ForeignKey, Boolean, JSON
)
from sqlalchemy.orm import relationship, DeclarativeBase


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), unique=True, nullable=False)
    normalized_name = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    jobs = relationship("SearchJob", back_populates="company")
    people = relationship("Person", back_populates="company")


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    requested_role = Column(String(255), nullable=False)
    normalized_role = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    jobs = relationship("SearchJob", back_populates="role")


class SearchJob(Base):
    __tablename__ = "search_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    status = Column(String(50), default="pending")   # pending | running | done | not_found | error
    attempts = Column(Integer, default=0)
    ai_provider = Column(String(100))
    search_provider = Column(String(100))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    company = relationship("Company", back_populates="jobs")
    role = relationship("Role", back_populates="jobs")
    people = relationship("Person", back_populates="job")


class Person(Base):
    __tablename__ = "people"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("search_jobs.id"), nullable=False)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)

    name = Column(String(255), nullable=False)
    actual_title = Column(String(255))
    linkedin_url = Column(String(500))
    requested_role = Column(String(255))
    company_name = Column(String(255))

    confidence_score = Column(Float, default=0.0)
    confidence_level = Column(String(20))   # High | Medium | Low
    confidence_reason = Column(Text)

    verification_status = Column(String(50), default="pending")  # verified | pending | rejected | needs_review
    evidence_summary = Column(Text)
    source_urls = Column(JSON, default=list)

    ai_provider = Column(String(100))
    search_provider = Column(String(100))

    checked_date = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    is_duplicate = Column(Boolean, default=False)
    reviewer_note = Column(Text)

    job = relationship("SearchJob", back_populates="people")
    company = relationship("Company", back_populates="people")
    sources = relationship("Source", back_populates="person")
    reviews = relationship("Review", back_populates="person")


class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, autoincrement=True)
    person_id = Column(Integer, ForeignKey("people.id"), nullable=False)
    url = Column(String(1000), nullable=False)
    title = Column(String(500))
    snippet = Column(Text)
    source_type = Column(String(100))   # linkedin | company_website | news | other
    reliability_score = Column(Float, default=0.5)
    fetched_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    person = relationship("Person", back_populates="sources")


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, autoincrement=True)
    person_id = Column(Integer, ForeignKey("people.id"), nullable=False)
    action = Column(String(50))   # approved | rejected | edited | noted | not_found
    note = Column(Text)
    reviewed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    person = relationship("Person", back_populates="reviews")


class APIUsage(Base):
    __tablename__ = "api_usage"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider_type = Column(String(20))   # ai | search
    provider_name = Column(String(100))
    model_name = Column(String(200))
    requests_made = Column(Integer, default=0)
    successful_requests = Column(Integer, default=0)
    failed_requests = Column(Integer, default=0)
    rate_limit_errors = Column(Integer, default=0)
    last_used = Column(DateTime)
    notes = Column(Text)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

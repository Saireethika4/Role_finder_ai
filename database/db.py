"""
Database engine setup and session factory.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager
from config.settings import DATABASE_URL
from database.models import Base, Person
from sqlalchemy import Index

_LOOKUPS = (Index("ix_people_job_status", Person.job_id, Person.verification_status),
            Index("ix_people_company_job", Person.company_id, Person.job_id))


engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    echo=False,
)

SessionLocal = sessionmaker(expire_on_commit=False, bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    """Create all tables if they do not exist."""
    Base.metadata.create_all(bind=engine)
    for index in _LOOKUPS:
        index.create(bind=engine, checkfirst=True)


@contextmanager
def get_db() -> Session:
    """Context manager that provides a transactional database session."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

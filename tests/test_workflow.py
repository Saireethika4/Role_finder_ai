import io
from unittest.mock import MagicMock
import pytest
from openpyxl import load_workbook
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import db
from database.models import Person, Source, APIUsage
from verification.verifier import verify_candidate
from verification.evidence import profile
from api import app


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    from tests.mock_workflow import install
    import utils.caching as caching
    from providers.ai_provider_manager import AIProviderManager
    from search.search_manager import SearchManager
    from extraction import page_fetcher
    from agent import role_agent
    for module, key in [(caching,"CACHE_DIR"), (AIProviderManager,"_build_providers"),
                        (SearchManager,"_build"), (page_fetcher,"fetch_page"),
                        (role_agent,"MAX_SEARCH_ATTEMPTS")]:
        monkeypatch.setattr(module, key, getattr(module, key))
    install(tmp_path)
    engine = create_engine("sqlite:///" + (tmp_path / "isolated.db").as_posix())
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker(bind=engine, expire_on_commit=False))
    with TestClient(app) as client:
        yield client
    engine.dispose()


def test_full_workflow(isolated):
    scope = {"roles":["CEO", "ceo"], "companies":["Acmefixture","Betafixture","Emptyfixture"]}
    assert len(isolated.post("/plan", json=scope).json()) == 3
    outcome = isolated.post("/run", json=scope).json()
    assert outcome == dict(total_tasks=3, completed=3, failed=0, people_found=2, not_found=1)
    assert isolated.get("/health").json()["stats"]["pending_reviews"] == 1
    records = isolated.get("/results").json()
    assert [p["verification_status"] for p in records["people"]] == ["verified","needs_review"]
    assert records["people"][0]["linkedin_url"] == "https://www.linkedin.com/in/synthetic-fixture"
    assert not records["people"][1]["linkedin_url"]
    assert records["jobs"][-1]["status"] == "not_found"
    with db.get_db() as session:
        assert session.query(Source).count() == 3
        assert session.query(APIUsage).filter_by(provider_name="mock-quota").one().rate_limit_errors > 0
    isolated.post("/run", json=scope)
    with db.get_db() as session:
        assert session.query(Person).count() == 2
    book = load_workbook(io.BytesIO(isolated.get("/export.xlsx").content))
    assert [s.max_row for s in book.worksheets[:4]] == [3,2,2,2]


def test_failure_is_not_absence(isolated, monkeypatch):
    from search.search_manager import SearchManager
    monkeypatch.setattr(SearchManager, "_build", lambda self: None)
    result = isolated.post("/run", json={"companies":["Fixture"],"roles":["CEO"]}).json()
    assert result["failed"] == 1 and result["not_found"] == 0
    assert isolated.get("/results").json()["jobs"][0]["status"] == "error"


def test_verification_requires_separate_publishers():
    ai = MagicMock()
    ai.complete.return_value = ("confirmed","mock")
    result = verify_candidate("Jane Jones","CEO","CEO","Acme",
              ["https://news.example.co.uk/a","https://www.example.co.uk/b"],
              ["Jane Jones is CEO of Acme","Acme CEO Jane Jones"], ai)
    assert result["status"] == "needs_review"
    assert not profile("https://example.net/linkedin.com/in/unknown")


def test_free_guard(monkeypatch):
    import config.settings as settings
    monkeypatch.setattr(settings, "LOCAL_ONLY", True)
    monkeypatch.setenv("GEMINI_FREE_ONLY","true")
    assert not settings.free_account("gemini")
    monkeypatch.setattr(settings, "LOCAL_ONLY", False)
    monkeypatch.setattr(settings, "OFFLINE", False)
    monkeypatch.delenv("GEMINI_FREE_ONLY")
    assert not settings.free_account("gemini")

"""Public indexed search fixtures. No network or production records."""
from unittest.mock import Mock
import pytest
from agent.job_planner import JobPlanner, company_label, title_pattern, phrase
from agent.agent_runner import AgentRunner
from extraction.content_extractor import indexed_profile
from search.search_manager import rank_hits, SearchManager
from tests.test_workflow import isolated
import re

URL = "https://in.linkedin.com/in/synthetic-test"


@pytest.mark.parametrize("query,actual", [
    ("HR", "Human Resources Manager"), ("hr", "HR Generalist"),
    ("HR Manager", "Manager - Human Resources"), ("QA Analyst","Quality Assurance Analyst"),
    ("Product Designer","Senior Product Designer"), ("Payroll Specialist","Payroll Specialist"),
    ("HR", "Head of HR"), ("Talent Acquisition Lead", "Talent Acquisition Lead")])
def test_custom_titles(query, actual):
    rows = indexed_profile(f"anita rao - {actual} at Nimbus Works | LinkedIn", "", URL,
                           "Nimbus Works Pvt. Ltd.", query)
    assert rows and rows[0]["name"] == "anita rao"
    assert rows[0]["title"] == actual


def test_wrong_employer_or_past_position():
    for title in ["Jane Doe - Former HR Manager at Acme", "Jane Doe - HR Manager at AcmeLabs",
                  "Jane Doe - HR Manager at Other Co | Acme"]:
        assert not indexed_profile(title, "", URL, "Acme", "HR Manager")


def test_buried_profile():
    results = [dict(title="Accurate dictionary definition",snippet="",url="https://example.org")] * 15
    results.append(dict(title="Test Name - HR at Accurate",snippet="",url=URL))
    assert rank_hits(results,re.compile(phrase("Accurate"),re.I), title_pattern("HR")) == results[-1:]


def test_custom_workflow(isolated,monkeypatch):
    from search import search_manager
    from utils import caching
    provider = Mock(name="index")
    provider.name = "searxng"
    provider.is_available.return_value = True
    provider.search.return_value = [dict(url="https://example.org/", title="Dictionary definition",snippet="")]
    def build(self):
        self._providers = [provider]
        self._limiter.wait = lambda: None
    monkeypatch.setattr(SearchManager, "_build", build)
    scope = dict(roles=["HR"],companies=["Nimbus Works Pvt Ltd"])
    assert isolated.post("/run", json=scope).json()["failed"] == 1
    caching.set("search", "prior search", [dict(url=URL, title="anita rao - HR Generalist at Nimbus Works", snippet="")])
    assert isolated.post("/run", json=scope).json()["people_found"] == 1
    result = isolated.get("/results").json()["people"][0]
    assert result["actual_title"] == "HR Generalist"
    assert result["verification_status"] == "needs_review"
    assert result["linkedin_url"] == URL

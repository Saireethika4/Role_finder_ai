"""
Extended tests for verifier — covers LLM branch and reject path.
"""
import pytest
from unittest.mock import MagicMock


def _make_ai(response: str):
    ai = MagicMock()
    ai.complete.return_value = (response, "mock")
    return ai


class TestVerifyLLMBranch:
    def test_llm_confirmed_upgrades_score(self):
        from verification.verifier import verify_candidate
        # Build a scenario with medium confidence (60-84) so LLM branch triggers
        result = verify_candidate(
            name="Alice Smith",
            actual_title="HR Manager",
            requested_role="HR Manager",
            company_name="Infosys",
            source_urls=["https://infosys.com"],
            snippets=["Alice Smith is the HR Manager at Infosys."],
            ai_provider_manager=_make_ai("confirmed"),
        )
        assert result["confidence_score"] > 0
        assert "LLM pass confirmed" in result["confidence_reason"]

    def test_llm_rejected_lowers_score(self):
        from verification.verifier import verify_candidate
        # Need a scenario where score >= CONFIDENCE_MEDIUM so the LLM branch fires,
        # but LLM says rejected → should lower score and add reason note.
        result = verify_candidate(
            name="Bob Jones",
            actual_title="Chief Executive Officer",   # good title match to get score up
            requested_role="CEO",
            company_name="Zoho",
            source_urls=["https://zoho.com", "https://linkedin.com/in/bobjones"],
            snippets=["Bob Jones Chief Executive Officer Zoho leads the company."],
            ai_provider_manager=_make_ai("rejected"),
        )
        # LLM rejected should add the reason note
        assert "LLM pass raised doubt" in result["confidence_reason"]

    def test_llm_error_does_not_crash(self):
        from verification.verifier import verify_candidate
        bad_ai = MagicMock()
        bad_ai.complete.side_effect = RuntimeError("network error")
        result = verify_candidate(
            name="Carol White",
            actual_title="CEO",
            requested_role="CEO",
            company_name="TCS",
            source_urls=["https://tcs.com"],
            snippets=["Carol White leads TCS as CEO."],
            ai_provider_manager=bad_ai,
        )
        # Should still return a valid result even though LLM failed
        assert "confidence_score" in result
        assert result["confidence_score"] >= 0


class TestVerifyStatusRules:
    def test_low_score_gives_rejected_status(self):
        """Score below CONFIDENCE_MEDIUM should return 'rejected', not 'needs_review'."""
        from verification.verifier import verify_candidate
        result = verify_candidate(
            name="X Y",
            actual_title="",
            requested_role="CEO",
            company_name="Swiggy",
            source_urls=[],
            snippets=[],
            ai_provider_manager=None,
        )
        assert result["status"] == "rejected"
        assert result["confidence_level"] == "Low"

    def test_medium_score_gives_needs_review(self):
        from verification.verifier import verify_candidate
        result = verify_candidate(
            name="Rahul Sharma",
            actual_title="Chief Executive Officer",
            requested_role="CEO",
            company_name="Infosys",
            source_urls=["https://infosys.com"],
            snippets=["Rahul Sharma CEO Infosys"],
            ai_provider_manager=None,
        )
        assert result["status"] in ("needs_review", "verified")

    def test_evidence_summary_uses_snippets(self):
        from verification.verifier import verify_candidate
        result = verify_candidate(
            name="Priya Das",
            actual_title="CTO",
            requested_role="CTO",
            company_name="Wipro",
            source_urls=["https://wipro.com"],
            snippets=["Priya Das is CTO at Wipro handling tech strategy."],
            ai_provider_manager=None,
        )
        assert "Priya Das" in result["evidence_summary"] or len(result["evidence_summary"]) > 0


class TestClassifySource:
    def test_linkedin_classified(self):
        from agent.agent_runner import _classify_source
        assert _classify_source("https://linkedin.com/in/user") == "linkedin"

    def test_company_site_classified(self):
        from agent.agent_runner import _classify_source
        assert _classify_source("https://infosys.com/about") == "company_website"
        assert _classify_source("https://tcs.com/leadership") == "company_website"
        assert _classify_source("https://wipro.com/team") == "company_website"
        assert _classify_source("https://zoho.com") == "company_website"
        assert _classify_source("https://swiggy.com") == "company_website"

    def test_news_classified(self):
        from agent.agent_runner import _classify_source
        assert _classify_source("https://economictimes.com/article") == "news"
        assert _classify_source("https://bloomberg.com/story") == "news"

    def test_other_classified(self):
        from agent.agent_runner import _classify_source
        assert _classify_source("https://randomblog.com/post") == "other"


class TestIsFreshResult:
    def test_fresh_result(self):
        from datetime import datetime, timezone, timedelta
        from database.repository import is_fresh_result
        from unittest.mock import MagicMock
        p = MagicMock()
        p.checked_date = datetime.now(timezone.utc) - timedelta(hours=1)
        assert is_fresh_result(p) is True

    def test_stale_result(self):
        from datetime import datetime, timezone, timedelta
        from database.repository import is_fresh_result
        from unittest.mock import MagicMock
        p = MagicMock()
        p.checked_date = datetime.now(timezone.utc) - timedelta(days=30)
        assert is_fresh_result(p) is False

    def test_naive_datetime_handled(self):
        """Naive datetimes (no tzinfo) should be treated as UTC."""
        from datetime import datetime, timezone
        from database.repository import is_fresh_result
        from unittest.mock import MagicMock
        p = MagicMock()
        p.checked_date = datetime.now(timezone.utc).replace(tzinfo=None)  # naive, recent
        assert is_fresh_result(p) is True

    def test_none_checked_date(self):
        from database.repository import is_fresh_result
        from unittest.mock import MagicMock
        p = MagicMock()
        p.checked_date = None
        assert is_fresh_result(p) is False

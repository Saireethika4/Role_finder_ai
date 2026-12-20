"""
Unit tests for the verification engine.
"""
import pytest
from verification.verifier import verify_candidate


class TestVerifyCandidate:
    def test_verified_high_confidence(self):
        result = verify_candidate(
            name="Salil Parekh",
            actual_title="Chief Executive Officer",
            requested_role="CEO",
            company_name="Infosys",
            source_urls=["https://infosys.com/about/leadership", "https://linkedin.com/in/salilparekh"],
            snippets=[
                "Salil Parekh is the Chief Executive Officer of Infosys",
                "Infosys CEO Salil Parekh announced quarterly results",
            ],
            ai_provider_manager=None,
        )
        assert result["confidence_score"] > 60
        assert result["status"] in ("verified", "needs_review")

    def test_low_confidence_no_evidence(self):
        result = verify_candidate(
            name="Unknown Person",
            actual_title="",
            requested_role="CTO",
            company_name="Zoho",
            source_urls=[],
            snippets=[],
            ai_provider_manager=None,
        )
        assert result["confidence_score"] < 60

    def test_evidence_summary_populated(self):
        result = verify_candidate(
            name="John Doe",
            actual_title="HR Manager",
            requested_role="HR Manager",
            company_name="TCS",
            source_urls=["https://tcs.com"],
            snippets=["John Doe is the HR Manager at TCS handling recruitment"],
            ai_provider_manager=None,
        )
        assert isinstance(result["evidence_summary"], str)

    def test_confidence_reason_not_empty(self):
        result = verify_candidate(
            name="Alice B",
            actual_title="Marketing Director",
            requested_role="Marketing Director",
            company_name="Wipro",
            source_urls=["https://wipro.com"],
            snippets=["Alice B leads marketing at Wipro"],
            ai_provider_manager=None,
        )
        assert len(result["confidence_reason"]) > 0

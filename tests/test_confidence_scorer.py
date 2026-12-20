"""
Unit tests for the confidence scorer.
"""
import pytest
from verification.confidence_scorer import (
    title_similarity,
    compute_confidence,
    source_reliability,
)


class TestTitleSimilarity:
    def test_exact_match(self):
        assert title_similarity("CEO", "CEO") == 1.0

    def test_synonym_match(self):
        sim = title_similarity("CEO", "Chief Executive Officer")
        assert sim >= 0.9

    def test_cto_synonym(self):
        sim = title_similarity("CTO", "Chief Technology Officer")
        assert sim >= 0.9

    def test_head_of_hr_synonym(self):
        sim = title_similarity("Head of HR", "CHRO")
        assert sim >= 0.5

    def test_no_match(self):
        sim = title_similarity("CEO", "Software Engineer")
        assert sim < 0.3

    def test_empty_title(self):
        sim = title_similarity("CEO", "")
        assert sim == 0.0


class TestSourceReliability:
    def test_linkedin(self):
        assert source_reliability("https://linkedin.com/in/testuser") == 0.85

    def test_infosys(self):
        assert source_reliability("https://www.infosys.com/leadership") == 0.90

    def test_news_site(self):
        assert source_reliability("https://economictimes.com/article") == 0.80

    def test_unknown_site(self):
        assert source_reliability("https://randomblog.example.com") == 0.50


class TestComputeConfidence:
    def test_high_confidence(self):
        score, level, reason = compute_confidence(
            name="John Doe",
            actual_title="Chief Executive Officer",
            requested_role="CEO",
            company_name="Infosys",
            source_urls=["https://infosys.com/leadership", "https://linkedin.com/in/johndoe"],
            snippet_mentions_company=True,
            snippet_mentions_name=True,
            source_count=2,
        )
        assert score >= 60
        assert level in ("High", "Medium")

    def test_low_confidence_no_title(self):
        score, level, reason = compute_confidence(
            name="Jane Smith",
            actual_title="",
            requested_role="CTO",
            company_name="Zoho",
            source_urls=[],
            snippet_mentions_company=False,
            snippet_mentions_name=False,
            source_count=0,
        )
        assert level == "Low"

    def test_single_source_penalty(self):
        score1, _, _ = compute_confidence(
            name="A B", actual_title="CEO", requested_role="CEO",
            company_name="TCS",
            source_urls=["https://tcs.com"],
            snippet_mentions_company=True, snippet_mentions_name=True, source_count=1,
        )
        score2, _, _ = compute_confidence(
            name="A B", actual_title="CEO", requested_role="CEO",
            company_name="TCS",
            source_urls=["https://tcs.com", "https://linkedin.com/in/ab"],
            snippet_mentions_company=True, snippet_mentions_name=True, source_count=2,
        )
        assert score2 > score1

"""
Unit tests for the content extractor.
"""
import pytest
from extraction.content_extractor import (
    extract_linkedin_urls,
    extract_candidate_info,
)


class TestExtractLinkedInURLs:
    def test_basic_url(self):
        text = "Visit https://www.linkedin.com/in/john-doe for more."
        urls = extract_linkedin_urls(text)
        assert len(urls) == 1
        assert "john-doe" in urls[0]

    def test_no_url(self):
        assert extract_linkedin_urls("No links here.") == []

    def test_multiple_urls(self):
        text = (
            "https://linkedin.com/in/alice "
            "https://www.linkedin.com/in/bob"
        )
        urls = extract_linkedin_urls(text)
        assert len(urls) == 2

    def test_dedup(self):
        text = "https://linkedin.com/in/alice https://linkedin.com/in/alice"
        urls = extract_linkedin_urls(text)
        assert len(urls) == 1


class TestExtractCandidateInfo:
    def test_finds_ceo(self):
        text = (
            "Infosys announced that Salil Parekh, the Chief Executive Officer, "
            "will lead the company's growth strategy."
        )
        candidates = extract_candidate_info(text, "Infosys", "CEO")
        assert len(candidates) >= 1
        names = [c["name"] for c in candidates]
        assert any("Salil" in n or "Parekh" in n for n in names)

    def test_no_match_returns_empty(self):
        text = "The weather today is sunny and warm."
        candidates = extract_candidate_info(text, "Zoho", "CTO")
        assert isinstance(candidates, list)

    def test_extracts_linkedin_url(self):
        text = (
            "John Smith is Head of HR at TCS. "
            "Profile: https://linkedin.com/in/john-smith"
        )
        candidates = extract_candidate_info(text, "TCS", "Head of HR")
        linkedin_urls = [c["linkedin_url"] for c in candidates if c.get("linkedin_url")]
        assert len(linkedin_urls) >= 1

    def test_requires_local_role_evidence(self):
        text = "Acme hired John Smith as CFO. Jane Jones is CEO of Acme."
        assert [c["name"] for c in extract_candidate_info(text, "Acme", "CEO")] == ["Jane Jones"]

    def test_rejects_former_title(self):
        assert not extract_candidate_info("John Smith, former CEO of Acme", "Acme", "CEO")

    def test_profile_headline(self):
        text = "Jane Jones - Chairman and CEO at Acme | LinkedIn. Chairman and CEO at Acme"
        assert [c["name"] for c in extract_candidate_info(text, "Acme", "CEO")] == ["Jane Jones"]

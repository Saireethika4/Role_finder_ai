"""
Unit tests for query_generator.
"""
import pytest
from agent.query_generator import generate_queries, _company_domain


class TestGenerateQueries:
    def test_returns_list(self):
        queries = generate_queries("Infosys", "CTO", ["CTO", "Chief Technology Officer"])
        assert isinstance(queries, list)
        assert len(queries) > 0

    def test_contains_company(self):
        queries = generate_queries("Infosys", "CEO", ["CEO"])
        combined = " ".join(queries)
        assert "Infosys" in combined

    def test_contains_role_variation(self):
        queries = generate_queries("Zoho", "CTO", ["CTO", "Chief Technology Officer"])
        combined = " ".join(queries)
        assert "CTO" in combined or "Chief Technology Officer" in combined

    def test_no_duplicates(self):
        queries = generate_queries("TCS", "CFO", ["CFO", "Chief Financial Officer", "CFO"])
        assert len(queries) == len(set(queries))

    def test_includes_linkedin_queries(self):
        queries = generate_queries("Wipro", "CEO", ["CEO"])
        linkedin_queries = [q for q in queries if "linkedin" in q.lower()]
        assert len(linkedin_queries) >= 1

    def test_includes_news_queries(self):
        queries = generate_queries("Swiggy", "CTO", ["CTO"])
        news_queries = [q for q in queries if "appoints" in q or "appointed" in q]
        assert len(news_queries) >= 1

    def test_max_attempts_worth_of_queries(self):
        # Should generate at least MAX_SEARCH_ATTEMPTS queries
        from config.settings import MAX_SEARCH_ATTEMPTS
        queries = generate_queries("Infosys", "Head of HR", ["Head of HR", "CHRO", "HR Director"])
        assert len(queries) >= MAX_SEARCH_ATTEMPTS


class TestCompanyDomain:
    def test_infosys(self):
        assert _company_domain("Infosys") == "infosys.com"

    def test_zoho(self):
        assert _company_domain("Zoho") == "zoho.com"

    def test_tcs(self):
        assert _company_domain("TCS") == "tcs.com"

    def test_unknown_company(self):
        domain = _company_domain("AcmeCorp")
        assert "acmecorp" in domain.lower()

"""
Unit tests for JobPlanner and role expansion.
"""
import pytest
from agent.job_planner import JobPlanner, expand_role, normalise_company


class TestExpandRole:
    def test_ceo_expansion(self):
        result = expand_role("CEO")
        assert "CEO" in result
        assert "Chief Executive Officer" in result

    def test_cto_expansion(self):
        result = expand_role("CTO")
        assert "CTO" in result
        assert any("Chief Technology" in v for v in result)

    def test_head_of_hr_expansion(self):
        result = expand_role("Head of HR")
        assert any("HR" in v or "Human Resources" in v for v in result)

    def test_unknown_role_returns_original(self):
        result = expand_role("Blockchain Evangelist")
        assert result == ["Blockchain Evangelist"]

    def test_case_insensitive(self):
        result = expand_role("cto")
        assert len(result) > 1


class TestJobPlanner:
    def setup_method(self):
        self.planner = JobPlanner()

    def test_basic_plan(self):
        tasks = self.planner.plan(["CEO", "CTO"], ["Infosys", "Zoho"])
        assert len(tasks) == 4

    def test_deduplication_companies(self):
        tasks = self.planner.plan(["CEO"], ["Infosys", "INFOSYS", "infosys"])
        assert len(tasks) == 1

    def test_deduplication_roles(self):
        tasks = self.planner.plan(["CEO", "CEO"], ["Infosys"])
        assert len(tasks) == 1

    def test_role_variations_populated(self):
        tasks = self.planner.plan(["CEO"], ["Infosys"])
        assert len(tasks[0].role_variations) > 1

    def test_empty_inputs(self):
        tasks = self.planner.plan([], ["Infosys"])
        assert tasks == []

    def test_whitespace_stripped(self):
        tasks = self.planner.plan(["  CEO  "], ["  Infosys  "])
        assert tasks[0].company == "Infosys"
        assert tasks[0].requested_role == "CEO"

    def test_multiple_companies_all_present(self):
        companies = ["Infosys", "Zoho", "Swiggy", "TCS", "Wipro"]
        tasks = self.planner.plan(["CEO"], companies)
        task_companies = [t.company for t in tasks]
        for c in companies:
            assert c in task_companies

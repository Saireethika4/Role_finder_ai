"""
Unit tests for Excel export.
"""
import pytest
from unittest.mock import MagicMock
from datetime import datetime


def _make_person(name, company, role, status, score=70.0, level="Medium"):
    p = MagicMock()
    p.name = name
    p.company_name = company
    p.requested_role = role
    p.actual_title = f"Test Title for {role}"
    p.linkedin_url = ""
    p.confidence_score = score
    p.confidence_level = level
    p.source_urls = ["http://example.com"]
    p.verification_status = status
    p.ai_provider = "gemini"
    p.checked_date = datetime(2025, 1, 1)
    p.evidence_summary = "Test evidence"
    return p


class TestExcelExport:
    def test_generates_bytes(self):
        from utils.excel_export import export_to_excel
        people = [
            _make_person("Alice", "Infosys", "CEO", "verified", 90.0, "High"),
            _make_person("Bob", "Zoho", "CTO", "pending"),
        ]
        result = export_to_excel(people)
        assert isinstance(result, bytes)
        assert len(result) > 1000  # Must produce a real Excel file

    def test_handles_empty_input(self):
        from utils.excel_export import export_to_excel
        result = export_to_excel([])
        assert isinstance(result, bytes)

    def test_workbook_has_sheets(self):
        from utils.excel_export import export_to_excel
        import openpyxl
        import io
        people = [_make_person("Carol", "TCS", "CFO", "verified", 88.0, "High")]
        result = export_to_excel(people)
        wb = openpyxl.load_workbook(io.BytesIO(result))
        assert "All Results" in wb.sheetnames
        assert "Verified Matches" in wb.sheetnames
        assert "Needs Review" in wb.sheetnames
        assert "Not Found" in wb.sheetnames

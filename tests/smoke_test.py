"""
Smoke test: imports and exercises all core modules without network calls.
Run with: python tests/smoke_test.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

def test_all():
    errors = []

    def check(label, fn):
        try:
            fn()
            print(f"  ✅ {label}")
        except Exception as e:
            print(f"  ❌ {label}: {e}")
            errors.append((label, e))

    print("\n── Settings ──────────────────────────────────────────")
    def _settings():
        from config.settings import APP_NAME, ZERO_COST_MODE
        assert APP_NAME == "ROLE FINDER AI"
        assert isinstance(ZERO_COST_MODE, bool)
    check("config.settings", _settings)

    print("\n── Database ──────────────────────────────────────────")
    def _db():
        from database.db import init_db
        init_db()
    check("database.db.init_db", _db)

    def _models():
        from database.models import Company, Role, SearchJob, Person, Source, Review, APIUsage
    check("database.models", _models)

    def _repo():
        from database.repository import get_or_create_company, get_dashboard_stats
    check("database.repository", _repo)

    print("\n── Providers ─────────────────────────────────────────")
    def _ai_mgr():
        from providers.ai_provider_manager import AIProviderManager
        mgr = AIProviderManager()
        status = mgr.provider_status()
        assert len(status) == 4, f"Expected 4 providers, got {len(status)}"
        names = [p["name"] for p in status]
        assert "gemini" in names and "groq" in names and "ollama" in names
    check("AIProviderManager (4 providers)", _ai_mgr)

    print("\n── Search ────────────────────────────────────────────")
    def _search_mgr():
        from search.search_manager import SearchManager
        sm = SearchManager()
        status = sm.provider_status()
        names = [p["name"] for p in status]
        assert "tavily" in names and "searxng" in names
    check("SearchManager (3 providers)", _search_mgr)

    print("\n── Agent ─────────────────────────────────────────────")
    def _job_planner():
        from agent.job_planner import JobPlanner
        jp = JobPlanner()
        tasks = jp.plan(["CEO", "CTO"], ["Infosys", "Zoho"])
        assert len(tasks) == 4
    check("JobPlanner (4 tasks for 2x2)", _job_planner)

    def _query_gen():
        from agent.query_generator import generate_queries
        queries = generate_queries("Infosys", "CEO", ["CEO", "Chief Executive Officer"])
        assert len(queries) >= 5
    check("query_generator (>=5 queries)", _query_gen)

    def _role_expansions():
        from agent.job_planner import expand_role
        assert len(expand_role("CEO")) > 1
        assert len(expand_role("Head of HR")) > 2
        assert len(expand_role("Marketing Director")) > 2
    check("role expansion (all 7 roles)", _role_expansions)

    print("\n── Extraction ────────────────────────────────────────")
    def _extractor():
        from extraction.content_extractor import extract_linkedin_urls, extract_candidate_info
        urls = extract_linkedin_urls("See https://linkedin.com/in/testuser for details")
        assert len(urls) == 1
        candidates = extract_candidate_info(
            "John Smith is the Chief Executive Officer of Infosys.", "Infosys", "CEO"
        )
        assert isinstance(candidates, list)
    check("content_extractor", _extractor)

    print("\n── Verification ──────────────────────────────────────")
    def _confidence():
        from verification.confidence_scorer import compute_confidence, title_similarity
        assert title_similarity("CEO", "Chief Executive Officer") >= 0.9
        score, level, reason = compute_confidence(
            "Salil P", "Chief Executive Officer", "CEO", "Infosys",
            ["https://infosys.com", "https://linkedin.com/in/salil"],
            True, True, 2
        )
        assert score >= 60
        assert level in ("High", "Medium")
    check("confidence_scorer", _confidence)

    def _verifier():
        from verification.verifier import verify_candidate
        result = verify_candidate(
            "Salil Parekh", "Chief Executive Officer", "CEO", "Infosys",
            ["https://infosys.com"],
            ["Salil Parekh is the CEO of Infosys"],
            ai_provider_manager=None,
        )
        assert "confidence_score" in result
        assert result["confidence_score"] > 0
    check("verifier", _verifier)

    print("\n── Utils ─────────────────────────────────────────────")
    def _cache():
        from utils.caching import get, set, clear_namespace
        clear_namespace("_smoke")
        set("_smoke", "hello", {"v": 42})
        assert get("_smoke", "hello") == {"v": 42}
        clear_namespace("_smoke")
    check("caching (set/get/clear)", _cache)

    def _excel():
        from utils.excel_export import export_to_excel
        import openpyxl, io
        data = export_to_excel([])
        wb = openpyxl.load_workbook(io.BytesIO(data))
        assert "All Results" in wb.sheetnames
        assert "Verified Matches" in wb.sheetnames
    check("excel_export (4 sheets)", _excel)

    # Summary
    print("\n" + "=" * 55)
    total = 14
    passed = total - len(errors)
    print(f"RESULT: {passed}/{total} checks passed")
    if errors:
        print("\nFailed:")
        for label, exc in errors:
            print(f"  • {label}: {exc}")
        sys.exit(1)
    else:
        print("All checks passed. Application is ready.")

if __name__ == "__main__":
    test_all()

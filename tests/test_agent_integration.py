"""
Integration test: runs the full AgentRunner pipeline with mocked
search and AI providers so no real network calls are made.
"""
import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.models import Base


MOCK_SEARCH_RESULTS = [
    {
        "url": "https://infosys.com/leadership",
        "title": "Infosys Leadership Team",
        "snippet": "Salil Parekh is the Chief Executive Officer of Infosys Limited.",
        "source": "mock",
    }
]

MOCK_LLM_EXTRACTION = '{"name": "Salil Parekh", "actual_title": "Chief Executive Officer", "linkedin_url": "https://linkedin.com/in/salilparekh", "confidence_note": "CEO match"}'

MOCK_QUERY_SELECTION = '{"choice": 1, "reason": "first query is most specific"}'


@pytest.fixture(autouse=True)
def use_test_db(tmp_path, monkeypatch):
    """Point DATABASE_URL at a temporary in-memory database."""
    db_url = "sqlite:///:memory:"
    monkeypatch.setenv("DATABASE_URL", db_url)

    # Patch the engine used by db.py
    import database.db as db_module
    from sqlalchemy import create_engine as ce
    engine = ce(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    from sqlalchemy.orm import sessionmaker as sm
    SessionLocal = sm(bind=engine, autoflush=False, autocommit=False)

    monkeypatch.setattr(db_module, "engine", engine)
    monkeypatch.setattr(db_module, "SessionLocal", SessionLocal)
    return engine


class TestAgentRunnerIntegration:
    def _make_mock_ai(self):
        ai = MagicMock()
        ai.active_provider_name = "mock_ai"
        ai.active_model_name = "mock-model"

        # Alternate between query selection and extraction responses
        call_count = [0]
        def _complete(prompt, system="", **kwargs):
            call_count[0] += 1
            if "choice" in prompt or "Available queries" in prompt:
                return MOCK_QUERY_SELECTION, "mock_ai"
            return MOCK_LLM_EXTRACTION, "mock_ai"

        ai.complete.side_effect = _complete
        return ai

    def _make_mock_search(self):
        search = MagicMock()
        search.active_provider = "mock_search"
        search.search.return_value = MOCK_SEARCH_RESULTS
        return search

    def test_full_pipeline_finds_candidate(self):
        from agent.job_planner import JobPlanner
        from agent.agent_runner import AgentRunner

        planner = JobPlanner()
        tasks = planner.plan(["CEO"], ["Infosys"])
        assert len(tasks) == 1

        runner = AgentRunner.__new__(AgentRunner)
        runner._ai = self._make_mock_ai()
        runner._search = self._make_mock_search()

        from agent.role_agent import RoleAgent
        runner._agent = RoleAgent(runner._ai, runner._search)
        runner._running = False
        runner._stop_requested = False

        # Patch fetch_page where it is used (inside extraction.page_fetcher)
        with patch("extraction.page_fetcher.fetch_page",
                   return_value="Salil Parekh is the Chief Executive Officer of Infosys."):
            summary = runner.run(tasks)

        assert summary["total_tasks"] == 1
        assert summary["completed"] == 1

    def test_not_found_when_no_candidates(self):
        from agent.job_planner import JobPlanner
        from agent.agent_runner import AgentRunner

        planner = JobPlanner()
        tasks = planner.plan(["CFO"], ["Swiggy"])

        runner = AgentRunner.__new__(AgentRunner)
        runner._ai = self._make_mock_ai()

        # Return empty search results
        mock_search = MagicMock()
        mock_search.active_provider = "mock_search"
        mock_search.search.return_value = []
        runner._search = mock_search

        from agent.role_agent import RoleAgent
        runner._agent = RoleAgent(runner._ai, runner._search)
        runner._running = False
        runner._stop_requested = False

        summary = runner.run(tasks)
        assert summary["not_found"] == 1

    def test_stop_flag_halts_processing(self):
        """Stop flag set during processing halts after the current task."""
        from agent.job_planner import SearchTask
        from agent.agent_runner import AgentRunner

        tasks = [
            SearchTask(company="Infosys", requested_role="CEO"),
            SearchTask(company="Zoho", requested_role="CTO"),
        ]

        runner = AgentRunner.__new__(AgentRunner)
        runner._ai = self._make_mock_ai()
        runner._search = self._make_mock_search()

        from agent.role_agent import RoleAgent
        runner._agent = RoleAgent(runner._ai, runner._search)
        runner._running = False
        runner._stop_requested = False

        process_count = [0]
        original_process = None

        def mock_process_task(task, on_status):
            process_count[0] += 1
            # Request stop after the first task
            runner._stop_requested = True
            return 1  # simulate finding 1 person

        runner._process_task = mock_process_task
        summary = runner.run(tasks)

        # Only the first task should have been processed; loop breaks before task 2
        assert process_count[0] == 1
        assert summary["completed"] == 1

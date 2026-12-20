"""Synthetic providers for isolated integration tests only."""
from pathlib import Path
import os
import time


def install(cache):
    import utils.caching as caching
    from providers.ai_provider_manager import AIProviderManager
    from search.search_manager import SearchManager
    from extraction import page_fetcher
    from agent import role_agent

    caching.CACHE_DIR = Path(cache)
    role_agent.MAX_SEARCH_ATTEMPTS = 3
    page_fetcher.fetch_page = lambda *args, **kwargs: None
    AIProviderManager._build_providers = lambda self: None

    class Quota:
        name = "mock-quota"

        def is_available(self):
            return True

        def search(self, query, max_results):
            raise RuntimeError("429 quota exhausted")

    class Index(Quota):
        name = "mock-index"

        def search(self, query, max_results):
            if "Slowfixture" in query:
                time.sleep(3)
            if "CEO" not in query:
                return []
            if "Acmefixture" in query:
                if "site:linkedin.com/in" in query:
                    return [dict(title="Alice Jones - CEO at Acmefixture", snippet="",
                                 url="https://www.linkedin.com/in/synthetic-fixture?test=1")]
                return [dict(title="Leadership", snippet="Alice Jones is CEO of Acmefixture.",
                             url="https://fixture.example.org/team")]
            if "Gammafixture" in query:
                return [dict(title="Our team", snippet="Carol Smith is CEO of Gammafixture.",
                             url="https://fixture.example.net/team")]
            if "Betafixture" in query:
                return [dict(title="Our team", snippet="Bob Smith is CEO of Betafixture.",
                             url="https://fixture.example.com/team")]
            return []

    def build(self):
        self._providers = [Quota(), Index()]
        self._limiter.wait = lambda: None

    SearchManager._build = build


if __name__ == "__main__":
    import sys
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    assert os.environ["DATABASE_URL"].endswith("/isolated.db")
    install(os.environ["MOCK_CACHE"])
    exec(compile((root / "app.py").read_bytes(), "app.py", "exec"))

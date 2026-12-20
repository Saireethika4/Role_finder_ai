"""Exercise each provider boundary without credentials or real network I/O."""
from types import SimpleNamespace
from unittest.mock import Mock
import pytest


def test_provider_adapters(monkeypatch):
    import config.settings as settings
    import requests
    import groq, exa_py, tavily
    from providers import gemini_provider, groq_provider, ollama_provider, openrouter_provider
    from search import tavily_search, exa_search, searxng_search
    monkeypatch.setattr(settings, "LOCAL_ONLY", False)
    monkeypatch.setattr(settings, "OFFLINE", False)
    for module, key in [(gemini_provider,"GEMINI"), (groq_provider,"GROQ"),
                        (tavily_search,"TAVILY"), (exa_search,"EXA"), (openrouter_provider,"OPENROUTER")]:
        monkeypatch.setenv(key + "_FREE_ONLY","true")
        monkeypatch.setattr(module,key + "_API_KEY","fake")
    response = Mock(status_code=200)
    post = Mock(return_value=response)
    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(requests, "get", Mock(return_value=response))
    response.json.return_value = {"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}
    assert gemini_provider.GeminiProvider().complete("hello") == "ok"
    response.json.return_value = {"choices":[{"message":{"content":"ok"}}]}
    assert openrouter_provider.OpenRouterProvider().complete("hello") == "ok"
    assert post.call_args.kwargs["json"]["model"].endswith(":free")
    monkeypatch.setattr(openrouter_provider,"OPENROUTER_FREE_MODELS",["bad:free-paid"])
    with pytest.raises(RuntimeError):
        openrouter_provider.OpenRouterProvider().complete("hello")
    local = ollama_provider.OllamaProvider()
    response.json.return_value = {"models":[{"name":local.model_name}],"response":"ok"}
    assert local.complete("hello") == "ok"
    client = Mock()
    monkeypatch.setattr(groq,"Groq",Mock(return_value=client))
    client.chat.completions.create.return_value.choices = [SimpleNamespace(message=SimpleNamespace(content="ok"))]
    assert groq_provider.GroqProvider().complete("hello") == "ok"
    monkeypatch.setattr(exa_py,"Exa",Mock(return_value=client))
    client.search.return_value.results = [SimpleNamespace(url="https://example.org",text="test")]
    assert exa_search.ExaSearch().search("hello")[0]["snippet"] == "test"
    monkeypatch.setattr(tavily,"TavilyClient",Mock(return_value=client))
    client.search.return_value = {"results":[{"url":"https://example.org","content":"test"}]}
    assert tavily_search.TavilySearch().search("hello")[0]["snippet"] == "test"
    response.json.return_value = client.search.return_value
    assert searxng_search.SearXNGSearch().search("hello")[0]["snippet"] == "test"

"""Check that UI preferences and connection routes never require a live search."""

from tests.test_workflow import isolated
from unittest.mock import Mock


def test_secret_roundtrip(isolated, monkeypatch):
    import connections

    fake = Mock()
    monkeypatch.setattr(connections, "vault", lambda: fake)
    monkeypatch.setattr(connections, "vault_names", set())
    monkeypatch.setattr(connections.settings, "LOCAL_ONLY", True)
    module = connections.modules["gemini"]
    monkeypatch.setattr(module, "GEMINI_API_KEY", "")
    secret = "sample-test-value"
    saved = isolated.post("/credentials/gemini", json={"key": secret})
    assert saved.json()["saved"]
    assert module.GEMINI_API_KEY == secret
    assert secret not in isolated.get("/connections").text + saved.text
    assert "disabled" in isolated.post("/connections/gemini", json={}).json()["message"]
    assert not isolated.post("/credentials/gemini", json={"remove": True}).json()[
        "saved"
    ]
    assert (
        isolated.post(
            "/credentials/gemini",
            json={"key": "test"},
            headers={"origin": "https://example.org"},
        ).status_code
        == 403
    )


def test_scope_and_threshold(isolated):
    scope = {
        "companies": ["Acmefixture"],
        "roles": ["CEO"],
        "ai": "rules",
        "attempts": 2,
        "threshold": 100,
    }
    assert isolated.post("/run", json=scope).json()["people_found"] == 1
    p = isolated.get("/results").json()["people"][0]
    assert p["verification_status"] == "needs_review"
    assert isolated.get("/agent").json()["done"] == 1
    assert (
        isolated.post("/agent/start", json=dict(scope, attempts=0)).status_code == 422
    )
    assert (
        isolated.post(
            "/review/" + str(p["id"]),
            json={"action": "edited", "name": "x", "title": "y", "link": "bad"},
        ).status_code
        == 422
    )

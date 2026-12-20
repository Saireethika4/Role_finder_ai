"""Local connection probes and OS-backed credentials. No secrets in responses."""

import requests
from fastapi import APIRouter, HTTPException, Request
from config import settings
from providers import gemini_provider, groq_provider, openrouter_provider
from search import tavily_search, exa_search
from providers.ollama_provider import OllamaProvider
from search.searxng_search import SearXNGSearch
from providers.ai_provider_manager import _switch_history
from search.search_manager import switches

router = APIRouter()
modules = dict(
    gemini=gemini_provider,
    groq=groq_provider,
    openrouter=openrouter_provider,
    tavily=tavily_search,
    exa=exa_search,
)
vault_names = set()
service = "RoleFinderAI"


def keyname(name):
    return name.upper() + "_API_KEY"


def vault():
    from keyring.backends.Windows import WinVaultKeyring

    return WinVaultKeyring()


def restore():
    try:
        store = vault()
        for name, module in modules.items():
            value = store.get_password(service + "." + name, name)
            if value:
                setattr(module, keyname(name), value)
                vault_names.add(name)
    except Exception:
        return


@router.post("/credentials/{name}")
async def credential(name: str, request: Request):
    if name not in modules:
        raise HTTPException(404, "Unknown service")
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise HTTPException(415, "JSON required")
    try:
        data = await request.json()
        value = data.get("key", "").strip()
        store = vault()
        if data.get("remove") is True:
            store.delete_password(service + "." + name, name)
            value = getattr(settings, keyname(name))
            vault_names.discard(name)
        elif value and len(value) < 4096 and value.isascii() and value.isprintable():
            store.set_password(service + "." + name, name, value)
            vault_names.add(name)
        else:
            raise HTTPException(422, "Enter a valid credential")
        setattr(modules[name], keyname(name), value)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            503, "Unable to access Windows Credential Manager"
        ) from None
    return {"saved": name in vault_names}


@router.get("/connections")
def connections():
    models = dict(
        gemini=settings.GEMINI_MODEL,
        groq=settings.GROQ_MODEL,
        openrouter=next(
            (m for m in settings.OPENROUTER_FREE_MODELS if m.endswith(":free")), ""
        ),
        ollama=settings.OLLAMA_MODEL,
    )
    items = []
    for name in ["gemini", "groq", "openrouter", "ollama", "tavily", "exa", "searxng"]:
        cloud = name in modules
        configured = bool(getattr(modules[name], keyname(name))) if cloud else True
        enabled = (
            settings.free_account(name)
            if cloud
            else name == "ollama" or not settings.OFFLINE
        )
        status = (
            "Not configured"
            if not configured
            else "Disabled"
            if not enabled
            else "Configured"
        )
        if not cloud and enabled:
            local = OllamaProvider() if name == "ollama" else SearXNGSearch()
            status = "Connected" if local.is_available() else "Disconnected"
        items.append(
            dict(
                name=name,
                model=models.get(name),
                cloud=cloud,
                enabled=enabled,
                configured=configured,
                stored=name in vault_names,
                status=status,
            )
        )
    return dict(
        items=items,
        offline=settings.OFFLINE,
        local=settings.LOCAL_ONLY,
        fallback=sorted(_switch_history + switches, key=lambda item: item["ts"])[-10:],
    )


@router.post("/connections/{name}")
def test_connection(name: str):
    if name in ("ollama", "searxng"):
        provider = OllamaProvider() if name == "ollama" else SearXNGSearch()
        return {
            "message": "Connected"
            if provider.is_available()
            else "Disconnected or disabled"
        }
    if name not in modules:
        raise HTTPException(404, "Unknown service")
    value = getattr(modules[name], keyname(name))
    if not value or not settings.free_account(name):
        return {"message": "Missing key or disabled by local free-tier settings"}
    endpoints = dict(
        gemini="https://generativelanguage.googleapis.com/v1beta/models",
        groq="https://api.groq.com/openai/v1/models",
        openrouter="https://openrouter.ai/api/v1/key",
        tavily="https://api.tavily.com/usage",
        exa="https://api.exa.ai/",
    )
    headers = {"Authorization": "Bearer " + value}
    if name == "gemini":
        headers = {"x-goog-api-key": value}
    if name == "exa":
        headers = {}
    try:
        r = requests.get(
            endpoints[name], headers=headers, timeout=6, allow_redirects=False
        )
        if name == "exa":
            return {"message": "Host reachable. Key unverified."}
        return {
            "message": "Connected"
            if r.ok
            else f"Connection failed (HTTP {r.status_code})"
        }
    except requests.RequestException:
        return {"message": "Connection failed"}

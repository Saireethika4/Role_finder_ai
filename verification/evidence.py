"""Conservative checks on published evidence, independent of model output."""
import re
from urllib.parse import urlsplit
import tldextract

_extract = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)
_PROFILE = re.compile(r"https?://(?:[a-z0-9-]+\.)*linkedin\.com/in/[\w%~-]+/?(?:[?#].*)?", re.I)


def profile(url):
    if _PROFILE.fullmatch(url or ""):
        return re.split(r"[?#]", url)[0].rstrip("/")
    return ""


def publisher(url):
    host = (urlsplit(url).hostname or "").lower()
    domain = _extract(host)
    return domain.top_domain_under_public_suffix or host


def corroborated(name, company, title, urls, snippets):
    def mentions(text, value):
        return value and re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", text, re.I)

    domains, excerpts = set(), set()
    for url, snippet in zip(urls, snippets):
        if not all(mentions(snippet, term) for term in (name, company, title)):
            continue
        if re.search(r"\b(former|previously|resigned|retired|stepped down|ex-)\b", snippet, re.I):
            continue
        domain = publisher(url)
        if not domain or domain in domains:
            continue
        excerpt = re.sub(r"\W", "", snippet.casefold())
        if excerpt in excerpts:
            continue
        domains.add(domain)
        excerpts.add(excerpt)
    return len(domains) >= 2

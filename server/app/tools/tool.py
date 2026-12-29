import time
import logging
import httpx
from duckduckgo_search import DDGS
from pydantic import BaseModel


def failure(provider, exc):
    logging.warning("search provider=%s error=%s status=%s", provider, type(exc).__name__,
                    getattr(getattr(exc, "response", None), "status_code", None))


class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str


def encyclopedia(query, limit=3):
    try:
        response = httpx.get("https://en.wikipedia.org/w/api.php", timeout=6,
                             headers={"User-Agent": "Lyra/0.1 (https://github.com/iamdainwi/lyra)"},
                             params={"action": "opensearch", "format": "json", "search": query, "limit": limit})
        response.raise_for_status()
        _, titles, descriptions, links = response.json()
        return [SearchResult(title=t, url=u, snippet=d or "") for t, d, u in zip(titles, descriptions, links)]
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        failure("wikipedia", exc)
        return []


def web_search(query: str, max_results: int = 3) -> list[SearchResult]:
    for attempt in range(2):
        if attempt:
            time.sleep(.4)
        try:
            with DDGS(timeout=7) as ddgs:
                rows = ddgs.text(query, max_results=max_results)
            hits = [SearchResult(title=r.get("title") or "", url=r["href"], snippet=r.get("body") or "")
                    for r in rows if r.get("href", "").startswith(("http://", "https://"))]
            if hits:
                return hits
        except Exception as exc:
            failure("duckduckgo", exc)
    return encyclopedia(query, max_results)


def papers(query, limit=4):
    """Discover scholarly primary sources. Only the fetched pages can be cited."""
    try:
        response = httpx.get("https://api.openalex.org/works", timeout=6, params={
            "search": query, "per-page": limit, "select": "title,primary_location,doi"})
        response.raise_for_status()
        hits = []
        for item in response.json()["results"]:
            url = (item.get("primary_location") or {}).get("landing_page_url") or item.get("doi")
            if url and url.startswith("https://"):
                hits.append(SearchResult(title=item.get("title") or "", url=url, snippet=""))
        return hits
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError) as exc:
        failure("openalex", exc)
        return []

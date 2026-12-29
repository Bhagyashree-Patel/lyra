"""Find dated articles when general web results miss a recent news topic."""
import asyncio
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree
import httpx
from bs4 import BeautifulSoup

FEEDS = (
    "https://feeds.bbci.co.uk/news/rss.xml",
    "https://feeds.bbci.co.uk/news/technology/rss.xml",
    "https://feeds.arstechnica.com/arstechnica/technology-lab",
)
AI_FEED = "https://techcrunch.com/category/artificial-intelligence/feed/"


async def articles(url):
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > 1_000_000:
                        return []
        return ElementTree.fromstring(body).findall("./channel/item")
    except (httpx.HTTPError, ElementTree.ParseError):
        return []


async def recent_hits(terms, tokenize):
    urls = FEEDS + ((AI_FEED,) if "ai" in terms else ())
    batches = await asyncio.gather(*(articles(url) for url in urls))
    now = datetime.now(UTC)
    seen, hits = set(), []
    for batch in batches:
        count = 0
        for item in batch:
            try:
                date = parsedate_to_datetime(item.findtext("pubDate", "")).astimezone(UTC)
            except (TypeError, ValueError, OverflowError):
                continue
            if not now - timedelta(days=7) <= date <= now:
                continue
            title, link = item.findtext("title", ""), item.findtext("link", "")
            if link in seen or not link.startswith("https://") or not terms.intersection(tokenize(title)):
                continue
            seen.add(link)
            description = BeautifulSoup(item.findtext("description", ""), "html.parser").get_text(" ", strip=True)
            hits.append(dict(title=title, url=link, published=date.date().isoformat(), description=description))
            count += 1
            if count == 2:
                break
    return sorted(hits, key=lambda h: h["published"], reverse=True)[:6]

import json
import logging
from collections import Counter
from app.research.ranking import similarities
from app.core.progress import publish
from app.research.news import recent_hits
from app.research.routing import FRESH, PRIVATE
import re
import asyncio
from app.research.state import ResearchState
from app.core.llm import infer
from app.tools.tool import web_search, encyclopedia, papers
from urllib.parse import urlsplit
from app.tools.extractor import extract_content as extract_html
from app.tools.deduplicator import deduplicate_sources


def keywords(question):
    terms = set(re.findall(r"\w{2,}", question.casefold()))
    if {"artificial", "intelligence"} <= terms:
        terms.difference_update({"artificial", "intelligence"})
        terms.add("ai")
    return terms - set("the how why can and what are for who does which when from where with that this about have is an to at it do by in as on of or be we us its please explain find search research web online give me tell would could should will was were has into than there their more some".split())


def best_passage(content, title, terms):
    # Score exactly the window visible to the critic and citation checker.
    words = re.sub(r"\s+", " ", content).strip()
    if not words:
        return None
    title_hits = terms & keywords(title)
    best = None
    for offset in range(0, len(words), 270):
        start = words.rfind(" ", max(0, offset-40), offset) + 1 if offset else 0
        if offset and not start:
            start = offset
        passage = words[start:start+540]
        hits = terms & keywords(passage)
        if terms and (not hits or len(hits | title_hits) < min(2, len(terms))):
            continue
        score = 2 * len(hits) + .6 * len(title_hits)
        if not best or score > best[0]:
            best = score, passage
        if start + 540 >= len(words):
            break
    return best


def compact(query):
    terms = subject(query)
    ordered = dict.fromkeys(word for word in re.findall(r"\w+", query.casefold()) if word in terms)
    if "ai" in terms:
        ordered["ai"] = None
    return " ".join(list(ordered)[:12]) or query[:160]


def subject(query):
    terms = keywords(query)
    if FRESH.search(query):
        terms = terms - {"latest", "current", "recent", "today", "new", "news", "updates",
                         "developments", "development", "developement", "developements", "world", "related", "regarding"} or terms
    return terms


def contextual_query(question, previous_web):
    """Resolve short references using only an already public search topic."""
    if (not previous_web or PRIVATE.search(previous_web)
            or re.search(r"[@\n`]|https?://|\d{6,}", previous_web)):
        return question
    if re.search(r"\b(it|its|that|those|them|this|these|there|the same)\b|^(and |what about |how about )", question, re.I):
        return f"{compact(previous_web)[:100]} — {question}"
    return question


def valid_expansion(original, candidate):
    terms = subject(original)
    return (bool(terms) and 5 <= len(candidate) <= 200 and not PRIVATE.search(candidate)
            and not re.search(r"[@\n`]|https?://", candidate)
            and len(terms & keywords(candidate)) >= min(2, len(terms)))


async def expand_query_node(state: ResearchState) -> ResearchState:
    original_query = state["original_query"]
    queries = [original_query]
    short = compact(original_query)
    if short and short.casefold() != original_query.casefold():
        queries.append(short + (" latest news" if FRESH.search(original_query) else ""))
    try:
        response = await infer(state["user_id"], """Return a JSON object with a queries array.
Write two short search phrases: one for primary evidence and one for limitations.
Preserve the question's subject and dates. Do not answer it.""",
                               {"question": original_query}, structured=True)
        candidates = json.loads(response).get("queries")
        if isinstance(candidates, list):
            for item in candidates:
                if isinstance(item, str) and valid_expansion(original_query, item):
                    queries.append(item.strip())
    except (RuntimeError, ValueError, AttributeError):
        pass
    return {"expanded_queries": list(dict.fromkeys(queries))[:3]}

async def search_node(state: ResearchState) -> ResearchState:
    queries = state["expanded_queries"]
    if state.get("debate_rounds"):
        queries = queries[-1:]

    # Run all search queries concurrently
    loop = asyncio.get_event_loop()
    async def run_search(query: str):
        results = await loop.run_in_executor(None, web_search, query, 5 if state["max_debate_rounds"] > 1 else 3)
        return [{"query": query, "title": r.title, "url": r.url, "snippet": r.snippet} for r in results]

    batches = await asyncio.gather(*[run_search(q) for q in queries], return_exceptions=True)
    all_results = [item for batch in batches if isinstance(batch, list) for item in batch]

    logging.info("retrieval session=%s queries=%d results=%d errors=%d", state.get("session_id"), len(queries), len(all_results), sum(isinstance(b, Exception) for b in batches))
    seen = set()
    state["search_results"] = []
    for hit in all_results:
        key = hit["url"].split("#")[0].rstrip("/")
        if key not in seen:
            seen.add(key)
            state["search_results"].append(hit)
    return state

class RetrievalError(ValueError):
    pass


async def extract_node(state: ResearchState) -> ResearchState:
    search_results = state["search_results"]
    terms = subject(state["original_query"])
    query = state["original_query"]
    counts = Counter()
    seen_urls = {s["url"] for s in state.get("deduplicated_context", [])}
    slots = asyncio.Semaphore(6)

    async def read(hit):
        url = hit["url"].split("#")[0]
        if url in seen_urls:
            return
        seen_urls.add(url)
        async with slots:
            content = await extract_html(url, timeout=6, paragraphs=bool(hit.get("published")))
        if not content:
            counts["unreadable"] += 1
            return
        counts["read"] += 1
        title = hit["title"]
        match = best_passage(content, title, terms)
        relevance, best = match or (0, content[:540])
        if hit.get("published"):
            candidates = [hit.get("description", ""), *content.splitlines()[:20]]
            relevant = [line.strip() for line in candidates if len(line) >= 60 and terms & keywords(line)
                        and not re.search(r"newsletter|sign up|subscribe|cookie policy", line, re.I)]
            if not relevant:
                counts["news_rejected"] += 1
                return
            best = max(relevant, key=lambda line: len(keywords(line) & keywords(title)))
            best = f"Published {hit['published']}. {best}"[:540]
        host = (urlsplit(url).hostname or "").removeprefix("www.")
        return dict(domain=host, score=relevance, excerpt=best, title=title, url=url,
                    content=content, dated=bool(hit.get("published")))

    async def collect(hits):
        rows = await asyncio.gather(*(read(hit) for hit in hits), return_exceptions=True)
        counts["fetch_errors"] += sum(isinstance(r, Exception) for r in rows)
        docs = [r for r in rows if isinstance(r, dict)]
        # Include two other windows so a page introduction cannot hide a paraphrase.
        windows = []
        for index, doc in enumerate(docs):
            windows.append((index, doc["excerpt"]))
            if not doc["dated"]:
                body = doc["content"]
                for start in (len(body)//3, 2*len(body)//3):
                    if start >= 540:
                        windows.append((index, body[start:start+540]))
        scores = await similarities(query, [text for _, text in windows])
        counts["embedded"] += len(scores or [])
        top = {}
        for (index, text), score in zip(windows, scores or []):
            if index not in top or score > top[index][0]:
                top[index] = score, text
        accepted = []
        for i, doc in enumerate(docs):
            semantic, passage = top.get(i, (0, doc["excerpt"]))
            if semantic >= .48 and not doc["score"]:
                doc["excerpt"] = passage
            if (not doc["score"] and semantic < .48) or (scores and semantic < .12 and not doc["dated"]):
                counts["irrelevant"] += 1
                continue
            doc["score"] += 5 * semantic + 3 * doc.pop("dated")
            if doc["domain"].endswith((".gov", ".edu", ".int")):
                doc["score"] += .5
            accepted.append(doc)
        return accepted

    hits = list(search_results)
    first = not state.get("debate_rounds")
    if first and FRESH.search(query):
        publish("node_update", node="news")
        dated = await recent_hits(terms, keywords)
        counts["news"] = len(dated)
        hits = dated + hits
    sources = await collect(hits)
    if first and (not sources or (state.get("max_debate_rounds", 1) > 1 and len(sources) < 2)):
        publish("node_update", node="fallback")
        short = compact(query)
        retry = short + (" recent announcements" if FRESH.search(query) else " overview")
        providers = [(web_search, retry)]
        if not FRESH.search(query):
            providers.extend([(encyclopedia, short), (papers, short)])
        batches = await asyncio.gather(*(asyncio.to_thread(fn, q) for fn, q in providers),
                                       return_exceptions=True)
        fallback = []
        for (provider, _), batch in zip(providers, batches):
            counts[provider.__name__] = len(batch) if isinstance(batch, list) else -1
            if isinstance(batch, list):
                fallback.extend(hit.model_dump() for hit in batch)
        sources.extend(await collect(fallback))
        state["expanded_queries"] = [*state["expanded_queries"], retry]
    logging.getLogger("uvicorn.error").log(logging.INFO if sources else logging.WARNING, "retrieval session=%s candidates=%d accepted=%d counts=%s",
                    state.get("session_id"), len(seen_urls), len(sources), dict(counts))
    if not sources and first:
        if not seen_urls:
            reason = "Search providers returned no results."
        elif not counts["read"]:
            reason = "The pages found could not be read."
        else:
            reason = "No relevant passages matched the question."
        raise RetrievalError(reason)
    ranked = sorted(sources, key=lambda s: -s["score"])
    seen = set()
    diverse, others = [], []
    for source in ranked:
        (others if source["domain"] in seen else diverse).append(source)
        seen.add(source["domain"])
    # Preserve reference numbers across a second evidence pass.
    state["sources"] = state.get("deduplicated_context", []) + diverse + others
    return state

async def deduplicate_node(state: ResearchState) -> ResearchState:
    sources = state["sources"]
    unique = deduplicate_sources(sources)
    # Syndicated text with different page furniture is still one passage.
    fingerprints = set()
    distinct = []
    for source in unique:
        fingerprint = " ".join(source["excerpt"].casefold().split())
        if fingerprint not in fingerprints:
            fingerprints.add(fingerprint)
            distinct.append(source)
    unique = distinct
    if not unique:
        raise ValueError("No readable sources")
    state["deduplicated_context"] = unique[:6 if state.get("debate_rounds") else 4]
    return state

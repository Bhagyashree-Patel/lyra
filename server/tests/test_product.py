import time
from concurrent.futures import ThreadPoolExecutor
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.main import app
from app.api.auth import get_current_user
from app.api.routes import research
from app.database import client
from app.database.models import User, ResearchSession
from app.core import llm
from app.research import nodes
from app.tools.tool import SearchResult


@pytest.fixture
def account(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    for module in (client, llm, research):
        monkeypatch.setattr(module, "engine", engine)
    SQLModel.metadata.create_all(engine)
    user = User(email="local@example.org")
    with Session(engine, expire_on_commit=False) as db:
        db.add(user)
        db.commit()
    app.dependency_overrides[get_current_user] = lambda: user
    try:
        with TestClient(app) as api:
            yield api, user
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def connect(api):
    assert api.post("/api/companion/poll", json={"model": "tinyllama:latest"}).is_success


def test_connection_and_disconnect(account):
    api, user = account
    query = {"query": "Why do tides happen?"}
    assert api.post("/api/research/", json=query).status_code == 409
    connect(api)
    assert api.get("/api/companion/").json()["online"]
    assert api.post("/api/research/", json=query | {"max_debate_rounds": 2}).status_code == 422
    api.delete("/api/companion/")
    assert not api.get("/api/companion/").json()["online"]


def test_hosted_companion_requires_sign_in(account):
    api, _ = account
    app.dependency_overrides.pop(get_current_user)
    assert api.post("/api/companion/poll", json={"model":"test"}).status_code == 401


def test_report(account, monkeypatch):
    api, user = account
    connect(api)
    # Prior reports must never block a self-hosted run.
    with Session(client.engine) as db:
        for _ in range(4):
            db.add(ResearchSession(original_query="previous", user_id=user.id, status="completed"))
        db.commit()
    url = "https://example.org/tides"
    monkeypatch.setattr(nodes, "web_search", lambda *_: [SearchResult(title="Ocean tides", url=url, snippet="Ocean tides")])

    async def excerpt(*args, **kwargs):
        return "The Moon's gravitational pull is the main cause of Earth's ocean tides. The Sun also affects tides."

    monkeypatch.setattr(nodes, "extract_html", excerpt)
    with ThreadPoolExecutor() as pool:
        request = pool.submit(api.post, "/api/research/", json={"query":"What causes ocean tides?", "mode":"research"})
        for reply in ['{"queries":[]}', "The Moon [1]", "The Sun also matters [1]", "Both bodies affect tides [1]."]:
            for _ in range(100):
                job = api.post("/api/companion/poll", json={"model":"tinyllama:latest"}).json()
                if job:
                    break
                if request.done():
                    pytest.fail(str(request.result().json()))
                time.sleep(.1)
            assert job and job["messages"][0]["role"] == "system"
            response = api.post("/api/companion/jobs/" + job["id"], json={"text":reply})
            assert response.is_success
        path = "/api/research/" + request.result().json()["session_id"]
    result = api.get(path + "/results").json()
    assert len(result["sources"]) == 1
    assert [m["agent"] for m in result["debate"]] == ["researcher", "critic"]
    assert url in result["answer"]["answer"]
    app.dependency_overrides[get_current_user] = lambda: User(id=uuid.uuid4(), email="other@example.org")
    assert api.get(path + "/results").status_code == 404


def test_fabricated_link_falls_back_to_original_excerpt(monkeypatch):
    import asyncio
    from app.research import agents

    async def fake(*args, **kwargs):
        return "Claim [1] from https://invented.test"

    monkeypatch.setattr(agents, "infer", fake)
    result = asyncio.run(agents.synthesizer_node({
        "user_id": uuid.uuid4(), "original_query": "What causes tides?", "debate": [],
        "deduplicated_context": [{"title": "Ocean tides", "url": "https://example.org",
                                  "excerpt": "The Moon affects tides."}],
    }))
    assert "invented" not in result["final_answer"]
    assert "The Moon affects tides." in result["final_answer"]
    assert "https://example.org" in result["final_answer"]


def test_local_answer_and_history(account, monkeypatch):
    api, _ = account
    connect(api)

    async def answer(user, prompt, question, on_token):
        on_token("Bonjour")
        return "Bonjour"

    monkeypatch.setattr(research, "infer", answer)
    result = api.post("/api/research/", json={"query": "Say hello in French"}).json()
    assert result["mode"] == "chat"
    path = "/api/research/" + result["session_id"]
    data = api.get(path + "/results").json()
    assert data["sources"] == [] and data["answer"]["answer"] == "Bonjour"
    assert api.patch(path, json={"pinned": True, "title": "Practice"}).is_success
    assert api.delete("/api/research/history").json()["deleted"] == 0
    assert api.get(path).json()["title"] == "Practice"
    assert api.delete(path).is_success
    assert api.get(path).status_code == 404


@pytest.mark.parametrize("query,mode", [
    ("Explain recursion", "chat"), ("Write a news story", "chat"),
    ("Translate today's news into German", "chat"), ("Weather today", "research"),
    ("Find studies on sleep", "research"), ("What is the current price of gold?", "research")
])
def test_auto(query, mode):
    from app.research.routing import route
    assert route(query, "auto") == mode
    assert route(query, "chat") == "chat"
    assert route(query, "research") == "research"


def test_citation_guards():
    from app.research.evidence import check_report
    sources = [{"url": "https://example.org", "excerpt": "The project enrolled 48 volunteers."}]
    assert "](<https" in check_report("The project enrolled 48 volunteers [1].", sources)
    for line in ("The project enrolled 51 volunteers [1].", "The project enrolled 48 volunteers [2].",
                 "The project did not enroll volunteers [1]."):
        assert "Source excerpts" in check_report(line, sources)


def test_second_search_is_bounded():
    from app.research.workflow import should_continue_debate
    state = dict(debate_rounds=1, max_debate_rounds=2, debate=[{"message": "SEARCH: ocean tides"}],
                 original_query="ocean tides", deduplicated_context=[])
    assert should_continue_debate(state) == "refine"
    state["debate_rounds"] = 2
    assert should_continue_debate(state) == "synthesize"


def test_search_recovery(monkeypatch):
    from app.tools import tool
    attempts = []
    def failed(**kwargs):
        attempts.append(kwargs)
        raise TimeoutError()
    monkeypatch.setattr(tool, "DDGS", failed)
    monkeypatch.setattr(tool, "encyclopedia", lambda q, limit: [q])
    assert tool.web_search("waves") == ["waves"]
    assert len(attempts) == 2


def test_streamed_follow_up(account, monkeypatch):
    import json
    api, _ = account
    connect(api)

    async def answer(user, prompt, question, on_token):
        on_token("Hello")
        on_token(" world")
        return "Hello world"

    monkeypatch.setattr(research, "infer", answer)
    result = api.post("/api/research/", json={"query": "Greetings", "mode": "chat"}).json()
    path = "/api/research/" + result["session_id"]
    reply = api.post(path + "/chat", json={"message": "Repeat", "stream": True})
    events = [json.loads(line) for line in reply.iter_lines()]
    assert [e["type"] for e in events] == ["token", "token", "final"]
    assert events[-1]["text"] == "Hello world"
    assert [m["content"] for m in api.get(path + "/results").json()["chat"]] == ["Repeat", "Hello world"]


def test_rank_passages():
    terms = nodes.keywords("What is softmax in transformer attention?")
    assert not nodes.best_passage("An electrical transformer supplies voltage.", "Power", terms)
    assert not nodes.best_passage("Read our privacy policy.", "Softmax transformer attention", terms)
    text = "Transformer maintenance. " * 35 + "Softmax normalizes transformer attention scores."
    score, passage = nodes.best_passage(text, "Attention", terms)
    assert "Softmax normalizes" in passage and len(passage) <= 540


def test_recent_articles(monkeypatch):
    import asyncio
    from datetime import UTC, datetime, timedelta
    from email.utils import format_datetime
    from xml.etree.ElementTree import Element, SubElement
    from app.research import news

    async def feed(url):
        for_test = []
        for age, title in [(12, "AI from last month"), (1, "WhatsApp"), (1, "Artificial intelligence update")]:
            item = Element("item")
            SubElement(item, "title").text = title
            SubElement(item, "link").text = "https://example.org/story"
            SubElement(item, "pubDate").text = format_datetime(datetime.now(UTC)-timedelta(days=age))
            for_test.append(item)
        return for_test

    monkeypatch.setattr(news, "articles", feed)
    terms = nodes.subject("What are the latest developement in AI world")
    assert terms == {"ai"}
    hits = asyncio.run(news.recent_hits(terms, nodes.keywords))
    assert [h["title"] for h in hits] == ["Artificial intelligence update"]


def test_news_keeps_unrelated_stories_separate():
    from app.research.agents import news_digest
    items = {str(i): dict(title=title, excerpt=f"Published 2026-12-1{i}. {title}",
                          url=f"https://example.org/{i}")
             for i, title in enumerate(["Call center AI", "Air traffic AI"], 1)}
    digest = news_digest(items, "Call center AI caused air traffic AI [1] [2].")
    assert "caused" not in digest
    assert digest.index("2026-12-12") < digest.index("2026-12-11")
    assert digest.count("https://example.org/") == 2


@pytest.mark.parametrize("question,expected", [
    ("Explain electric current", "chat"),
    ("What are research methods?", "chat"),
    ("Translate today's news into Spanish", "chat"),
    ("Don't search the web for today's news", "chat"),
    ("Explain the evidence in your answer", "chat"),
    ("What are the latest developement in AI world", "research"),
    ("What’s new in Python?", "research"),
    ("Who won the finals?", "research"),
    ("Show me today's exchange rate", "research"),
    ("Find studies about battery life", "research"),
])
def test_automatic_tool_selection(question, expected):
    from app.research.routing import route
    assert route(question, "auto") == expected


def test_auto_follow_up_search_excludes_local_context(account, monkeypatch):
    api, _ = account
    connect(api)
    calls = []

    async def execute(state, mode):
        calls.append((mode, state["original_query"]))
        return {**state, "final_answer": "OK"}

    monkeypatch.setattr(research, "execute", execute)
    session = api.post("/api/research/", json={"query": "My private notes"}).json()
    path = "/api/research/" + session["session_id"] + "/chat"
    result = api.post(path, json={"message": "Latest AI news", "mode": "auto", "stream": True})
    import json
    events = [json.loads(line) for line in result.iter_lines()]
    assert events[0]["node"] == "planning"
    assert events[-1]["text"] == "OK"
    assert len(api.get("/api/research/history").json()) == 1
    chat = api.get(path.removesuffix("chat")+"results").json()["chat"]
    assert [m["content"] for m in chat] == ["Latest AI news", "OK"]
    assert calls == [("chat", "My private notes"), ("research", "Latest AI news")]


def test_news_excerpt_with_closing_quote():
    from app.research.agents import news_digest
    text = "The controller described the rollout of the new system as “confusing.”"
    item = dict(title="New system", excerpt="Published 2026-12-19. " + text,
                url="https://example.org/story")
    assert text in news_digest({"1": item}, "")

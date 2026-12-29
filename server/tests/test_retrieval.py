import asyncio
import pytest
from app.research import nodes, workflow
from app.research.evidence import supported, check_report
from app.tools.tool import SearchResult


@pytest.mark.parametrize("query", ["What's new in AI?", "What is new in AI?", "Latest AI developments",
                                  "What's the latest news about artificial intelligence?"])
def test_paraphrases(query):
    assert nodes.subject(query) == {"ai"}
    assert nodes.best_passage("AI systems support voice calls.", "Voice models", nodes.subject(query))


def test_private_context_and_ambiguous_followup():
    question = "What's new about it?"
    assert nodes.contextual_query(question, "Latest battery research").startswith("battery")
    assert nodes.contextual_query(question, "private confidential notes") == question
    assert nodes.contextual_query(question, "email me@example.org") == question
    assert nodes.contextual_query("Latest AI news", "ocean tides") == "Latest AI news"


def test_critic_stays_on_topic():
    state = dict(original_query="ocean tides", debate=[{"message": "SEARCH: celebrity news"}],
                 deduplicated_context=[{"domain": "a"}, {"domain": "b"}])
    assert workflow.extra_query(state) is None
    state["debate"][0]["message"] = "SEARCH: ocean tides independent study"
    assert workflow.extra_query(state) == "ocean tides independent study"


def test_claim_scope():
    assert not supported("Sales rose 12%.", "Sales fell 12%.")
    assert not supported("Revenue reached 10 billion.", "Revenue reached 10 million.")
    assert not supported("Sales rose 12%.", "Sales rose 8%. Prices rose 12%.")
    sources = [dict(url="https://a.org", excerpt="Sales rose 8%."),
               dict(url="https://b.org", excerpt="A different study.")]
    assert "Source excerpts" in check_report("Sales rose 8% [1][2].", sources)


def test_recovery_after_irrelevant_provider(monkeypatch):
    calls = []
    def retry(q):
        calls.append(q)
        return []
    def papers(q):
        return [SearchResult(url="https://example.org/paper", title="Ocean tides", snippet="")]
    async def read(url, **kwargs):
        return "Ocean tides depend on gravity." if "paper" in url else "Television shows"
    monkeypatch.setattr(nodes, "extract_html", read)
    monkeypatch.setattr(nodes, "web_search", retry)
    monkeypatch.setattr(nodes, "encyclopedia", retry)
    monkeypatch.setattr(nodes, "papers", papers)
    result = asyncio.run(nodes.extract_node(dict(original_query="What causes ocean tides?",
        expanded_queries=[], search_results=[dict(title="Other", url="https://example.org/other")])))
    assert len(calls) == 2
    assert result["sources"][0]["url"].endswith("paper")


def test_empty_providers_are_bounded(monkeypatch):
    calls = []
    def empty(q):
        calls.append(q)
        return []
    for name in ["web_search", "encyclopedia", "papers"]:
        monkeypatch.setattr(nodes, name, empty)
    with pytest.raises(nodes.RetrievalError, match="no results"):
        asyncio.run(nodes.extract_node(dict(original_query="Ocean tides", expanded_queries=[], search_results=[])))
    assert len(calls) == 3


def test_semantic_recovery(monkeypatch):
    async def read(url, **kwargs):
        return "The moon pulls the seas into periodic bulges."
    async def scores(question, windows):
        return [.62]
    monkeypatch.setattr(nodes, "extract_html", read)
    monkeypatch.setattr(nodes, "similarities", scores)
    result = asyncio.run(nodes.extract_node(dict(original_query="What causes ocean tides?",
        expanded_queries=[], search_results=[dict(title="Gravity", url="https://example.org")])) )
    assert len(result["sources"]) == 1


def test_news_format_matches_search_intent():
    from app.research.agents import roundup
    source = {"excerpt": "Published 2026-12-19. An announcement."}
    assert roundup(dict(original_query="What's new in AI?", deduplicated_context=[source])) == {"1": source}

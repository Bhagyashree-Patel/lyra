"""Conservative, local-only routing. Never send a prompt to a search service to classify it."""
import re

FRESH = re.compile(r"\b(latest|what['’]?s new|what is new|current(?:ly)?|yesterday|today(?:'s)?|tonight|tomorrow|recent(?:ly)?|news|headlines|updates|developments|weather|forecast|live score|price of|right now|this (week|month|year)|as of 20\d\d|up.to.date|who (?:is|runs) the (?:president|prime minister|ceo))\b", re.I)
EVIDENCE = re.compile(r"\b(research|investigate|verify|fact.check|look up|search (?:for|the web|online)|find (?:me )?(?:sources|studies|papers)|cite|citations?|evidence|with sources|according to|studies (show|say)|systematic review)\b", re.I)
TRANSFORM = re.compile(r"^(?:(?:please|can you|could you)\s+)*(write|rewrite|translate|compose|proofread|rephrase|summari[sz]e (?:this|the following)|draft|debug|edit|format|make me|tell me a (?:story|joke))\b", re.I)


PRIVATE = re.compile(
    r"\b(local only|offline|private|confidential|password|api key|access token|no (?:web|internet|search|browsing|tools)|"
    r"(?:without|avoid|never|do not|don['’]?t) (?:using |use |accessing |access |a |the )*(?:web|internet|online|search\w*|brows\w*|tools))\b", re.I)
LOOKUP = re.compile(
    r"\b(who won|who leads|who is (?:the )?(?:ceo|president|prime minister)|"
    r"stock price|exchange rate|how much does .+ cost|opening hours|release date|"
    r"what happened|what['’]?s new|breaking changes|official docs|official documentation|"
    r"browse the web|search online|check online|find articles|provide sources)\b", re.I)
CONCEPT = re.compile(
    r"\b((?:electric|alternating|direct|ocean) current|current (?:directory|working directory|variable|account)|"
    r"research (?:methods?|methodology|design|question)|binary search|search algorithm)\b", re.I)
REFERENCES = re.compile(
    r"^(?:summari[sz]e|explain|compare|list|show|repeat|expand on) (?:the |your |these |those )?"
    r"(?:above|report|answer|findings|sources|citations|evidence|results)\b", re.I)


def route(query: str, mode: str) -> str:
    if mode != "auto":
        return mode
    query = query.strip()
    if (PRIVATE.search(query) or TRANSFORM.search(query) or REFERENCES.search(query)
            or any(marker in query for marker in ("@", "“", "`", "\n"))):
        return "chat"
    intent = CONCEPT.sub(" ", query)
    return "research" if any(pattern.search(intent) for pattern in (LOOKUP, FRESH, EVIDENCE)) else "chat"

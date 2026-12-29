"""Conservative citation checks, not a guarantee of factual correctness."""
import re

REF = re.compile(r"\[(\d{1,4})\]")
NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?:%)?")
STOP = set("are the and for this that with has was were have from both these will but their into they can not than which source".split())


def supported(claim, passage):
    # A number or negation from a neighbouring sentence cannot support this claim.
    return any(sentence_support(claim, sentence)
               for sentence in re.split(r"(?<=[.!?])\s+|\n+", passage) if sentence)


def sentence_support(claim, passage):
    def terms(text):
        return set(re.findall(r"[^\W\d_]{3,}", text.casefold())) - STOP
    words = terms(claim)
    shared = words & terms(passage)
    if not words or len(shared) < min(2, len(words)) or len(shared) / len(words) < .45:
        return False
    # Preserve explicit amounts and their units, including percentages.
    units = r"(?i)\b\d+(?:[.,]\d+)*\s*(?:million|billion|trillion|kg|km|mg|years?|days?|hours?)\b"
    def amounts(text):
        return {re.sub(r"\s+", "", v.casefold()) for v in re.findall(units, text)}
    if not amounts(claim) <= amounts(passage):
        return False
    if not set(NUMBER.findall(claim)).issubset(NUMBER.findall(passage)):
        return False
    directions = ({"rose", "increased", "grew", "higher"}, {"fell", "decreased", "lower", "declined"})
    if any(words & group and not terms(passage) & group for group in directions):
        return False
    negation = r"\b(?:no|never|not|cannot|without)\b|n't\b"
    return bool(re.search(negation, claim, re.I)) == bool(re.search(negation, passage, re.I))


def check_report(report, sources):
    accepted = []
    rejected = 0
    for line in report.splitlines():
        line = line.strip()
        if not line:
            continue
        refs = [int(i) for i in REF.findall(line)]
        text = REF.sub("", line)
        if (not refs or re.search(r"https?://|www\.|\]\(|^(researcher|critic|system):", line, re.I)
                or any(i < 1 or i > len(sources) for i in refs)):
            rejected += 1
            continue
        excerpts = [sources[i-1]["excerpt"][:540] for i in refs]
        claims = re.split(r"(?<=[.!?])\s+(?=\w)", text.strip())
        if (not all(any(supported(claim, passage) for passage in excerpts) for claim in claims)
                or not all(any(supported(claim, passage) for claim in claims) for passage in excerpts)):
            rejected += 1
            continue
        def link(match):
            i = int(match[1])
            return f"[{i}](<{sources[i-1]['url']}>)"
        accepted.append(REF.sub(link, line))
    if accepted:
        if rejected:
            accepted.append("*Some text was omitted because it could not be matched to the cited passages.*")
        return "\n\n".join(accepted)
    parts = ["### Source excerpts", "I couldn’t match the answer to the evidence. Here are the retrieved passages."]
    for i, source in enumerate(sources, 1):
        quote = re.sub(r"([\\*_<>{}\[\]`])", r"\\\1", source["excerpt"][:450])
        parts.append(f"> {quote.replace(chr(10), ' ')}\n\n[Source {i}](<{source['url']}>)")
    return "\n\n".join(parts)

"""Fixed retrieval and citation checks. Run in the local API container via stdin."""
import asyncio
import json
from app.research.nodes import subject, best_passage
from app.research.ranking import similarities
from app.research.evidence import supported

CASES = [
    ("What's new in AI?", "AI systems support multilingual calls.", "Phone batteries last two days."),
    ("What causes ocean tides?", "Gravity from the Moon and Sun pulls Earth's seas into periodic bulges.", "A transformer model uses attention."),
    ("How do solar panels generate electricity?", "Photovoltaic cells convert sunlight into electrical power.", "Clouds block the sun."),
    ("How is softmax used in transformer attention?", "Softmax normalizes transformer attention weights.", "A power transformer changes voltage."),
    ("Why do urban areas stay hot at night?", "City surfaces release stored heat after sunset.", "Stars appear in the night sky."),
]
CLAIMS = [
    ("Sales rose 12%.", "Sales rose 12%.", True),
    ("Sales rose 12%.", "Sales fell 12%.", False),
    ("Sales rose 12%.", "Sales rose 8%. Prices rose 12%.", False),
    ("The experiment failed.", "The experiment did not fail.", False),
    ("Revenue reached 10 billion.", "Revenue reached 10 million.", False),
    ("The project enrolled 48 volunteers.", "The project enrolled 48 volunteers.", True),
]


async def main():
    results = []
    for question, good, bad in CASES:
        scores = await similarities(question, [good, bad])
        if scores is None:
            raise RuntimeError("Install all-minilm before benchmarking semantic ranking")
        lexical = [best_passage(text, "", subject(question)) for text in [good, bad]]
        ranked = [(match[0] if match else 0) + score * 5 if (match or score >= .48) and score >= .12 else 0
                  for match, score in zip(lexical, scores)]
        results.append(dict(question=question, keyword_hit=bool(lexical[0] and (not lexical[1] or lexical[0][0] > lexical[1][0])),
                            hybrid_hit=ranked[0] > ranked[1], scores=[round(s, 3) for s in scores]))
    print(json.dumps(dict(retrieval=results, claims_correct=sum(supported(c, s) == expected
          for c, s, expected in CLAIMS), claims_total=len(CLAIMS)), indent=2))


if __name__ == "__main__":
    asyncio.run(main())

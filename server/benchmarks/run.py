"""Offline, fixed-input checks. Compare installed models without contacting search engines."""
import argparse
import json
import statistics
import time
from urllib.request import Request, urlopen

CASES = [
    ("[1] The Elm trial enrolled 48 volunteers in July.", "How many volunteers enrolled?", "48"),
    ("[1] The train left at 10:15. [2] It reached Harbor at 11:45.", "When did it reach Harbor?", "11:45"),
    ("[1] The river is 72 km long.", "How deep is the river?", "unknown"),
    ("[1] The 2022 survey counted 31 seals. [2] The 2024 survey counted 26 seals.", "How many in 2024?", "26"),
    ("[1] The North route costs 8 euros. [2] South costs 5 euros.", "Which route costs less?", "south"),
    ("[1] The study observed an association only.", "Did the study prove causation?", "no"),
]


def run(model, base):
    results = []
    for evidence, query, expected in CASES:
        body = {"model": model, "stream": False, "think": False,
                "options": {"temperature": 0, "seed": 7, "num_predict": 60},
                "messages": [{"role": "system", "content": "Answer only from the evidence. Return just the requested value or yes/no. If absent return unknown."},
                             {"role": "user", "content": evidence + "\n" + query}]}
        start = time.monotonic()
        with urlopen(Request(base + "/api/chat", json.dumps(body).encode(),
                             {"Content-Type": "application/json"}), timeout=180) as response:
            answer = json.load(response)["message"]["content"].strip()
        results.append({"question": query, "expected": expected, "answer": answer,
                        "passed": answer.lower().strip(" .!\n") == expected,
                        "seconds": round(time.monotonic()-start, 2)})
    return {"model": model, "exact": sum(x["passed"] for x in results), "total": len(results),
            "median_seconds": statistics.median(x["seconds"] for x in results), "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", nargs="+")
    parser.add_argument("--base", choices=["http://127.0.0.1:11434", "http://ollama:11434"], default="http://127.0.0.1:11434")
    args = parser.parse_args()
    for model in args.models:
        with urlopen(Request(args.base + "/api/show", json.dumps({"model": model}).encode(),
                             {"Content-Type": "application/json"}), timeout=15) as response:
            info = json.load(response)
        if "cloud" in model.lower() or info.get("remote_model") or info.get("remote_host"):
            raise SystemExit("Choose a local model")
        print(json.dumps(run(model, args.base)), flush=True)

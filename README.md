# Lyra

Lyra is an open-source research app that runs in your browser. It searches the web, extracts relevant passages, and uses a local Ollama model to draft, critique and synthesize a report. You can inspect sources and ask follow-up questions.

## Quick start

Install and start [Docker Desktop](https://www.docker.com/products/docker-desktop/) or Docker Engine with Compose v2. Download and extract the project. In the folder containing `compose.yaml`, run

```sh
docker compose up --build
```

Open [Lyra on your computer](http://127.0.0.1:3000). The first run downloads the images and a local model. When Ollama shows a green status, ask a question.

Docker handles the web app, API, SQLite storage and Ollama. You do not need an account, an API key, a separate Ollama installation or the desktop companion.

See [the local guide](START.md) for model selection, troubleshooting and restart instructions.

## How research works

1. Lyra keeps the original question and asks the model for related search queries.
2. The API searches the web, reads pages, ranks passages using keywords and local embeddings, and removes duplicates. If no usable evidence survives, it retries with a shorter query and alternate providers.
3. A researcher drafts findings. A critic checks them against the same excerpts.
4. A final pass writes the report. Lyra links numbered citations to retrieved pages and can show excerpts if the model produces unusable citations.

Read the sources before relying on claims. A model can cite a real source that does not support its conclusion.

## Privacy and storage

Inference and history stay on your computer in the default installation. Search phrases go to the search provider, and the app contacts public websites. The local instance is single-user and has no sign-in. Keep ports 3000 and 8000 on loopback.

## Development

- `client/` contains the Next.js website and research workspace.
- `server/` contains FastAPI, LangGraph and the retrieval pipeline.
- `compose.yaml` runs the single-user app.
- `companion/` lets you [use a model installed on your Mac](RUNNING.md) or connect to a separately hosted workspace.
- [Design notes](docs/design-notes.md) preserve the original proposals for reference.

To build the public website, use Node 24 and pnpm 10.30.3 from the repository root.

```sh
cd client
pnpm install --frozen-lockfile
pnpm lint
pnpm build
```

With both workspace flags unset, publish only `client/out/`. The build generates a downloadable local source ZIP from an allowlist. The public site does not require a backend. Set `NEXT_PUBLIC_LYRA_LOCAL=1` to build the local workspace instead. The Dockerfile sets it automatically.

For the backend tests, run `uv run pytest` in `server/`. Tests use local fixtures.

## License

[MIT](LICENSE). Downloaded models and dependencies retain their own licenses.

## Everyday questions

Auto uses local English language rules to choose when to search. Local only disables automatic web access and is remembered in this browser. Select Research for a single forced search. **Research** sends search terms to DuckDuckGo and can fall back to Wikipedia and OpenAlex. For recent topics Lyra also checks dated publisher feeds. Quick reviews one draft. Deep can repeat the search and review once. Web follow-ups stay in the same conversation with sources under each answer. For short references like “What’s new about it?”, Lyra may reuse keywords from the last web question. Local-only turns are excluded.

The browser streams Docker answers and marks research drafts until the final check. The updated Mac companion also streams replies. Source checks compare citation numbers, words, numbers and negation against excerpts. They can reject valid paraphrases or miss factual errors.

## Local release checks

Run `cd server && uv run --frozen pytest -q` from the repository root. In a separate terminal run `cd client && pnpm install --frozen-lockfile && pnpm lint && pnpm build`. From the root run `python3 scripts/release.py`. Verify with `cd dist && shasum -a 256 -c SHA256SUMS`. The website archive includes the local download. Extract lyra-local.zip and follow START.md for a clean install. No deployment is required.

Run `python3 server/benchmarks/run.py qwen2.5:1.5b` against an installed local Ollama model. The [sample runs](server/benchmarks/results.json) scored 4/6 for Qwen 1.5B in Docker and 0/6 for TinyLlama on Mac. This small extraction test penalizes extra prose. It measures exact answers to fixed passages and cannot predict overall research accuracy.

## Research diagnostics

Docker downloads all-minilm in the background for local semantic ranking. If unavailable, keyword ranking still works. To retry installation use `docker compose exec ollama ollama pull all-minilm`.

Use `docker compose logs api` and look for retrieval entries. Each shows a session ID, page counts, unreadable pages, rejected candidates and the number of embedded passages. The counters omit prompt and page text. A successful streaming HTTP response can still contain a failed search event.

From the repository root with Docker running, execute `docker compose exec -T api .venv/bin/python - < server/benchmarks/retrieval.py`. The fixed examples compare ranking on paired passages and test sentence-level claim checks. They do not measure live provider availability or general factual accuracy.

# Lyra Companion

## Local use on macOS

Start Lyra with the [Docker instructions](START.md), then open Lyra Companion. Type a question in the Mac window and press Return. Follow-ups, history and sources use the same local workspace as the browser.

The bottom menu selects the inference model. Choose **Docker default** to use the bundled model, or start Ollama on your Mac and choose an installed model. Selection connects automatically and is remembered on this Mac. Refresh updates the list. Keep the app open while using a Mac model. Closing it returns inference to Docker.

For source-based use, install the dependencies from `companion/requirements.txt` and run `python3 companion/lyra.py`. For a packaged build, unzip `companion/Lyra-Companion-macOS.zip`.

## Optional authenticated workspace

Only follow the steps below when your API is hosted separately.

Lyra uses Supabase for sign-in, PostgreSQL for account data, and FastAPI for web retrieval and coordination. All model inference happens in the connected Mac app. The server sends prompts to that app and receives model output. Search queries reach the search provider. Reports, source content, debate messages and follow-up conversations are stored online.

## Start the service

1. Set `LYRA_WORKSPACE=1` in the client environment. Copy each project's `.env.example` to `.env` and supply the database URL, Supabase project URL and public browser key. Use a private PostgreSQL database or schema accessible only to the API. Do not expose the application tables through a public data API. Use the same Supabase project for both services and configure its email confirmation redirect to your web origin.
2. In `server`, run `uv sync --frozen` and `uv run uvicorn app.main:app --port 8000`. Startup creates missing tables. Run one API worker for live progress. Active research runs in that process. Drain ongoing work before a restart.
3. In `client`, run `pnpm install --frozen-lockfile` and `pnpm dev`. Visit http://localhost:3000 and create an account. The production build uses `pnpm build` and `pnpm start`. Set the API URL to the origin only, with HTTPS outside local development. Update allowed web origins in `server/app/main.py` when changing domains.
4. For public hosting, restrict server outbound web retrieval to public HTTP and HTTPS destinations at the network boundary. Disable proxy buffering on research streams. Allow at least five minutes for follow-up requests.

## Connect a Mac

Install Ollama and pull a local chat model. Use `ollama list` to check installed models. Set `OLLAMA_NO_CLOUD=1` for the Ollama process and restart it to enforce local-only operation at the daemon level. See the [Ollama FAQ](https://docs.ollama.com/faq).

For hosted use only, launch the app from a terminal with `LYRA_API_URL` set to the HTTPS API origin, `SUPABASE_URL` set to your project origin, and `SUPABASE_ANON_KEY` set to the same public value as the website. Set `LYRA_WEB_URL` to the hosted web origin for the browser shortcut. Use your normal Lyra email and password to sign in to that workspace. Leave these environment variables unset for local use.

Keep the companion running while research is active. The browser may close. One researcher draft, one critique and one synthesis use the same evidence.

## Verification and packaging

Run `uv run pytest` in server and `pnpm lint && pnpm build` in client. To rebuild the macOS application, install `companion/requirements.txt` in a Tk-enabled Python environment on Apple silicon and run `sh companion/build.sh` at the repository root. Before external distribution, sign the app with an Apple Developer ID, notarize it, staple the ticket and distribute the approved build.

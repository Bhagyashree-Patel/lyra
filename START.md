# Lyra on your computer

1. Start Docker Desktop, or Docker Engine with Compose v2.
2. In a terminal in the directory containing compose.yaml, run `docker compose up --build`.
3. Visit [Lyra](http://127.0.0.1:3000). Wait for the green Ollama status before submitting a question.

The first run downloads container images and qwen2.5:1.5b and a small local ranking model (all-minilm, about 45 MB). You need internet access for installation, model downloads, search and source retrieval. Model inference runs locally. Your browser connects to the UI on port 3000 and the API on port 8000. Both bind to loopback. This single-user setup has no login. Keep both ports private.

Press Ctrl+C to stop. Run `docker compose up` to restart. History and models persist in the Docker volumes named lyra_history and lyra_models. Removing those volumes removes your data.


Review the original sources before relying on a report. A reference points to a retrieved page, but the model can still misread it. The MIT license covers Lyra's code. Models and third-party software have separate terms.

## Ask a question

Auto chooses whether to search using local rules. Choose Local only for private questions or Research to force a search. Research sends search terms to external providers and reads public pages. Quick runs a single review. Deep can search again when evidence is missing. Drafts can change during citation checks. Follow-up searches stay in the conversation and may reuse keywords from a previous web question to resolve references. Local-only messages are excluded from search.

Select the model name under the question to install or switch models. If a download stalls, check disk space and connectivity, then retry. Inspect `docker compose logs api ollama` for startup errors. Use Stop to interrupt a run and History to reopen, rename, pin or delete it. Clearing history keeps pins and running questions. Download Markdown or print a completed answer from the browser before deleting it.

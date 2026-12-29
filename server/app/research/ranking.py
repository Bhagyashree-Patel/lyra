"""Optional local semantic reranking. No remote embedding service or automatic pulls."""
import logging
import math
import httpx
from app.core.config import settings

log = logging.getLogger(__name__)


async def similarities(question, passages):
    if not settings.lyra_local or not passages:
        return None
    try:
        async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
            model = "all-minilm"
            info = await client.post(settings.lyra_ollama + "/api/show", json={"model": model})
            info.raise_for_status()
            metadata = info.json()
            if metadata.get("remote_model") or metadata.get("remote_host"):
                return None
            response = await client.post(settings.lyra_ollama + "/api/embed", json={
                "model": model, "input": [question[:600], *passages], "truncate": True})
            response.raise_for_status()
            query, *vectors = response.json()["embeddings"]
            if len(vectors) != len(passages):
                raise ValueError("Incomplete embedding batch")
            # Ollama returns unit length embeddings.
            scores = [math.sumprod(query, v) for v in vectors]
            if all(math.isfinite(x) for x in scores):
                return scores
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        log.info("semantic ranking unavailable error=%s", type(exc).__name__)
    return None

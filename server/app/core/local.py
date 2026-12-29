"""Single-user inference. Only explicit local mode can reach this adapter."""
import json
import httpx
from fastapi import HTTPException
from app.core.config import settings


async def available(model=None) -> bool:
    try:
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            response = await client.post(settings.lyra_ollama + "/api/show", json={"model": model or settings.lyra_model})
            response.raise_for_status()
            info = response.json()
            return not info.get("remote_model") and not info.get("remote_host")
    except (httpx.HTTPError, ValueError):
        return False


async def require_model():
    if not await available():
        raise HTTPException(503, "Waiting for the local model. Check the Ollama download and try again.")


async def generate(payload, on_token=None):
    await require_model()
    body = {
        "model": settings.lyra_model,
        "messages": payload["messages"],
        "stream": bool(on_token),
        "options": {"num_ctx": 4096, "num_predict": min(900, max(1, int(payload.get("budget", 900)))), "temperature": 0.15},
    }
    if payload["structured"]:
        body["format"] = {"type": "object", "properties": {
            "queries": {"type": "array", "items": {"type": "string"}, "maxItems": 2}
        }, "required": ["queries"]}
        body["options"]["num_predict"] = 150
    try:
        async with httpx.AsyncClient(timeout=300, trust_env=False) as client:
            if on_token:
                chunks = []
                async with client.stream("POST", settings.lyra_ollama + "/api/chat", json=body) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        item = json.loads(line)
                        chunk = item["message"]["content"]
                        if chunk:
                            chunks.append(chunk)
                            on_token(chunk)
                        if item.get("done") and chunks:
                            return "".join(chunks).strip()
                raise RuntimeError("Interrupted model response")
            response = await client.post(settings.lyra_ollama + "/api/chat", json=body)
            response.raise_for_status()
            result = response.json()["message"]["content"].strip()
            if result:
                return result
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise RuntimeError("Local generation failed") from exc
    raise RuntimeError("No model response")

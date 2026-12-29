"""Single-user local model management. No hosted routes or arbitrary registries."""
import asyncio
import logging
import json
from pathlib import Path
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.core.config import settings
from app.core.local import available

router = APIRouter(prefix="/api/local/models")
DEFAULT = settings.lyra_model
CATALOG = sorted({DEFAULT, "qwen2.5:0.5b", "qwen2.5:1.5b", "qwen2.5:3b", "qwen2.5:7b"})
progress = {"active": False, "status": "", "percent": None}
task = None
ranking_task = None


def preference():
    return Path(settings.database_url.removeprefix("sqlite:///")).with_suffix(".model.json")


def restore():
    path = preference()
    if path.is_file():
        try:
            saved = json.loads(path.read_text())
            if saved["default"] == DEFAULT and saved["model"] in CATALOG:
                settings.lyra_model = saved["model"]
        except (ValueError, KeyError, OSError):
            pass


async def installed():
    async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
        result = await client.get(settings.lyra_ollama + "/api/tags")
        result.raise_for_status()
        return [m["name"] for m in result.json()["models"] if not m.get("remote_model")
                and not m["name"].startswith("all-minilm") and "cloud" not in m["name"].lower() and "completion" in m.get("capabilities", ["completion"])]


async def download(name):
    try:
        async with httpx.AsyncClient(timeout=180, trust_env=False) as client:
            async with client.stream("POST", settings.lyra_ollama + "/api/pull",
                                     json={"model": name, "stream": True}) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise ValueError()
                    total = data.get("total")
                    progress.update(status=data.get("status", "Downloading"),
                                    percent=int(100 * data.get("completed", 0) / total) if total else None)
        if not await available(name):
            raise ValueError()
        progress.update(status="Installed", percent=100)
    except (httpx.HTTPError, ValueError, KeyError):
        progress.update(status="Download failed. Check the network and free space, then retry.", percent=None)
    finally:
        progress["active"] = False


def start_download(name):
    global task
    if progress["active"]:
        raise HTTPException(409, "A model is already downloading")
    progress.update(active=True, model=name, status="Starting download", percent=None)
    task = asyncio.create_task(download(name))


async def bootstrap():
    if not await available():
        start_download(settings.lyra_model)
        awaitable = task
    else:
        awaitable = None

    async def prepare_ranking():
        if awaitable:
            await awaitable
        if not await available("all-minilm"):
            try:
                async with httpx.AsyncClient(timeout=180, trust_env=False) as client:
                    response = await client.post(settings.lyra_ollama + "/api/pull",
                                                 json={"model": "all-minilm", "stream": False})
                    response.raise_for_status()
            except httpx.HTTPError:
                logging.warning("Optional ranking model unavailable. Using keyword ranking.")

    global ranking_task
    ranking_task = asyncio.create_task(prepare_ranking())


class Choice(BaseModel):
    model: str


@router.get("")
async def list_models():
    try:
        names = await installed()
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(503, "Ollama is unavailable")
    return {"installed": names, "catalog": CATALOG, "selected": settings.lyra_model, "progress": progress}


@router.post("/install")
async def install(body: Choice):
    if body.model not in CATALOG:
        raise HTTPException(422, "Select a listed local model")
    start_download(body.model)
    return progress


@router.post("/select")
async def choose(body: Choice):
    if body.model not in await installed() or not await available(body.model):
        raise HTTPException(422, "Select an installed local model")
    path = preference()
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps({"default": DEFAULT, "model": body.model}))
    temp.replace(path)
    settings.lyra_model = body.model
    return {"model": body.model}

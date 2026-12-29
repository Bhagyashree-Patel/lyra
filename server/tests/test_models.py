import asyncio
import httpx
import pytest
from fastapi import HTTPException
from app.api import models


def test_install_progress_and_selection(tmp_path, monkeypatch):
    name = "qwen2.5:3b"
    monkeypatch.setattr(models, "progress", {"active": False})
    monkeypatch.setattr(models, "task", None)
    monkeypatch.setattr(models.settings, "database_url", f"sqlite:///{tmp_path}/history.db")
    monkeypatch.setattr(models.settings, "lyra_model", models.DEFAULT)
    client = httpx.AsyncClient
    calls = []

    def respond(request):
        calls.append(request.url.path)
        if request.url.path == "/api/pull":
            return httpx.Response(200, text='{"status":"downloading","completed":1,"total":2}\n{"status":"success"}\n')
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": name}, {"name": "remote:cloud"}]})
        return httpx.Response(200, json={})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: client(transport=httpx.MockTransport(respond), **kw))

    async def scenario():
        with pytest.raises(HTTPException):
            await models.install(models.Choice(model="remote:cloud"))
        assert not calls
        await models.install(models.Choice(model=name))
        await models.task
        assert models.progress["percent"] == 100
        assert await models.installed() == [name]
        await models.choose(models.Choice(model=name))
        models.settings.lyra_model = models.DEFAULT
        models.restore()
        assert models.settings.lyra_model == name

    asyncio.run(scenario())

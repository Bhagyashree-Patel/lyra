import asyncio
import os
from pathlib import Path
import subprocess
import sys

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.tools import extractor


def test_single_user_workspace(tmp_path):
    # Start a fresh app so import-time settings cannot leak into the account tests.
    env = dict(os.environ, LYRA_LOCAL="1", DATABASE_URL=f"sqlite:///{tmp_path}/local.db")
    env.pop("SUPABASE_URL", None)
    env.pop("SUPABASE_JWT_SECRET", None)
    subprocess.run([sys.executable, "-c", """
from fastapi.testclient import TestClient
from app.main import app
with TestClient(app, base_url="http://127.0.0.1:8000") as client:
    assert client.get("/api/research/history").json() == []
    assert client.post("/api/companion/poll", json={"model": "my-mac"}).json() == {}
    assert client.get("/api/local/status").json() == {"online": True, "model": "my-mac", "companion": True}
    assert client.delete("/api/companion/").is_success
    assert client.get("/api/companion/").json()["online"] is False
    assert client.get("/api/research/history", headers={"Origin":"https://external.invalid"}).status_code == 403
"""], check=True, env=env, cwd=Path(__file__).resolve().parents[1])


@pytest.mark.parametrize("override", [
    {"database_url": "postgresql://example.org/lyra"},
    {"lyra_ollama": "https://example.org"},
    {"lyra_model": "example:cloud"},
])
def test_local_mode_requires_local_resources(override):
    with pytest.raises(ValidationError):
        Settings(lyra_local=True, **override)


def test_real_html_buffer(monkeypatch):
    async def allow_fixture(_):
        return True

    transport = httpx.MockTransport(lambda req: httpx.Response(
        200, headers={"Content-Type": "text/html"},
        content=b"<html><nav>Menu</nav><article>Ocean tides</article></html>",
    ))
    client = httpx.AsyncClient(transport=transport)
    monkeypatch.setattr(extractor, "public_url", allow_fixture)
    monkeypatch.setattr(extractor.httpx, "AsyncClient", lambda **kw: client)
    assert asyncio.run(extractor.extract_content("https://example.org")) == "Ocean tides"

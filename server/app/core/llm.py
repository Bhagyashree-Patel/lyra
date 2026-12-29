from app.core.config import settings
from app.core.local import generate
import asyncio
import json
from datetime import timedelta

from sqlmodel import Session

from app.api.companion import now, online, streams
from app.database.client import engine
from app.database.models import Companion, InferenceJob


async def infer(user_id, system: str, data: dict | str, *, structured=False, on_token=None, budget=900) -> str:
    """Queue a bounded request for the account's desktop. Never connect to a hosted model."""
    payload = {"messages": [
        {"role": "system", "content": system},
        {"role": "user", "content": data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)},
    ], "structured": structured, "budget": budget}
    with Session(engine) as db:
        connected = online(db.get(Companion, user_id))
    if not connected:
        if settings.lyra_local:
            return await generate(payload, on_token)
        raise RuntimeError("Companion disconnected")
    payload["stream"] = bool(on_token)
    job = InferenceJob(user_id=user_id, payload=json.dumps(payload), expires=now()+timedelta(minutes=5))
    key = job.id
    with Session(engine) as db:
        db.add(job)
        db.commit()
    sent = False
    def forward(text):
        nonlocal sent
        sent = True
        on_token(text)
    if on_token:
        streams[user_id, key] = forward
    try:
        async with asyncio.timeout(300):
            while True:
                await asyncio.sleep(1)
                with Session(engine) as db:
                    result = db.get(InferenceJob, key).result
                    connected = online(db.get(Companion, user_id))
                if result is None and not connected:
                    if settings.lyra_local:
                        return await generate(payload, on_token)
                    raise RuntimeError("Companion disconnected")
                if result is not None:
                    if not result:
                        raise RuntimeError("Local model returned no text")
                    if on_token and not sent:
                        on_token(result)
                    return result
    finally:
        streams.pop((user_id, key), None)
        with Session(engine) as db:
            row = db.get(InferenceJob, key)
            if row:
                db.delete(row)
                db.commit()

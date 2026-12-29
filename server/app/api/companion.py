from datetime import UTC, datetime, timedelta
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.api.auth import get_current_user
from app.database.client import get_session
from app.database.models import Companion, InferenceJob, User

router = APIRouter(prefix="/api/companion")


def now():
    return datetime.now(UTC).replace(tzinfo=None)


def online(device):
    return bool(device and device.last_seen and now() - device.last_seen < timedelta(seconds=25))


@router.get("/")
def status(user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    device = db.get(Companion, user.id)
    return {"online": online(device), "model": device.model if device else None}


@router.delete("/")
def disconnect(user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    device = db.get(Companion, user.id)
    if device:
        db.delete(device)
        db.commit()
    return {"online": False}


class Heartbeat(BaseModel):
    model: str = Field(min_length=1, max_length=150)
    busy: bool = False


@router.post("/poll")
def poll(body: Heartbeat, user: User = Depends(get_current_user), db: Session = Depends(get_session)):
    device = db.get(Companion, user.id) or Companion(user_id=user.id)
    if not device.last_seen or (now() - device.last_seen).total_seconds() > 6 or device.model != body.model:
        device.last_seen = now()
        device.model = body.model
        db.add(device)
        db.commit()
    if not body.busy:
        job = db.exec(select(InferenceJob).where(
            InferenceJob.user_id == device.user_id, InferenceJob.result == None,
            InferenceJob.expires > now()
        ).order_by(InferenceJob.expires)).first()
        if job:
            return {"id": str(job.id), **json.loads(job.payload)}
    return {}


class Result(BaseModel):
    text: str = Field(max_length=32000)


@router.post("/jobs/{job_id}")
def finish(job_id: uuid.UUID, body: Result, user: User = Depends(get_current_user),
           db: Session = Depends(get_session)):
    job = db.get(InferenceJob, job_id)
    if not job or job.user_id != user.id or job.expires <= now() or job.result is not None:
        raise HTTPException(404, "Job unavailable")
    job.result = body.text.strip()
    db.add(job)
    db.commit()
    return {"ok": True}


# The inference queue and research streams share one application worker.
streams = {}


@router.post("/jobs/{job_id}/chunk")
async def chunk(job_id: uuid.UUID, body: Result, user: User = Depends(get_current_user)):
    stream = streams.get((user.id, job_id))
    if not stream:
        raise HTTPException(404, "Job unavailable")
    stream(body.text)
    return {"ok": True}

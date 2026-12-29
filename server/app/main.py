from uuid import UUID
from fastapi import Depends, Request
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from sqlmodel import Session
from app.database import client
from app.database.models import Companion, User
from app.api.auth import get_current_user
from app.core.local import available

LOCAL_ID = UUID(int=1)
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import contextlib

from app.core.config import settings
from app.database.client import init_db
from app.api.routes import research
from app.api import companion, models

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.lyra_local:
        with Session(client.engine) as db:
            if not db.get(User, LOCAL_ID):
                db.add(User(id=LOCAL_ID, email="local@localhost", name="Local workspace"))
                db.commit()
        models.restore()
        if settings.lyra_ollama == "http://ollama:11434":
            await models.bootstrap()
    yield
    for task in (models.task, models.ranking_task):
        if task and not task.done():
            task.cancel()

app = FastAPI(title=settings.app_name, lifespan=lifespan)

# Allow CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"] if settings.lyra_local else [
        "http://localhost:3000",
        "http://localhost:3001",
        "https://lyra.iamdainwi.dev",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if settings.lyra_local:
    app.include_router(models.router)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def local_origin(request: Request, call_next):
        if request.headers.get("origin") not in (None, "http://localhost:3000", "http://127.0.0.1:3000", "http://127.0.0.1:8000"):
            return JSONResponse({"detail": "Local access only"}, status_code=403)
        return await call_next(request)

    def local_user(db: Session = Depends(client.get_session)):
        return db.get(User, LOCAL_ID)

    app.dependency_overrides[get_current_user] = local_user

    @app.get("/api/local/status")
    async def local_status(db: Session = Depends(client.get_session)):
        device = db.get(Companion, LOCAL_ID)
        if companion.online(device):
            return {"online": True, "model": device.model, "companion": True}
        return {"online": await available(), "model": settings.lyra_model, "progress": models.progress}

app.include_router(companion.router)
app.include_router(research.router, prefix="/api/research", tags=["Research"])

@app.get("/")
def health_check():
    return {"status": "ok", "app": settings.app_name}

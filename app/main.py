from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (registers the tables on Base.metadata)
from app.db import Base, engine
from app.routers import applications  # with the other imports


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create any missing tables at startup. Bigger projects use migrations (Alembic) instead.
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title="JobTrack API", version="0.1.0", lifespan=lifespan)
app.include_router(applications.router)  # right after app = FastAPI(...)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

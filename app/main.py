from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.db.base import Base
from app.db.session import engine
from app.models import entities as _entities  # noqa: F401
from app.routers import (
    analytics,
    applicants,
    applications,
    auth,
    interviews,
    jobs,
    resumes,
)
from app.services.storage import upload_dir


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    upload_dir()  # make sure the upload folder exists
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Backend for managing jobs, applicants, resumes, interviews and the hiring pipeline.",
    lifespan=lifespan,
)

for module in (auth, jobs, applicants, applications, resumes, interviews, analytics):
    app.include_router(module.router)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}

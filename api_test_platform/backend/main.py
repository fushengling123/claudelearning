"""FastAPI 入口。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import engine, Base
import models  # noqa: F401 — ensure all ORM models are registered before create_all

Base.metadata.create_all(bind=engine)

app = FastAPI(title="API Test Platform", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

from routers import projects, executions, schedules, dashboard, reports
from services.apscheduler_service import load_all_schedules

app.include_router(projects.router, prefix="/api", tags=["projects"])
app.include_router(executions.router, prefix="/api", tags=["executions"])
app.include_router(schedules.router, prefix="/api", tags=["schedules"])
app.include_router(dashboard.router, prefix="/api", tags=["dashboard"])
app.include_router(reports.router, prefix="/api", tags=["reports"])

@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.on_event("startup")
def startup():
    load_all_schedules()

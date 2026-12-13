from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import admin_router, auth_router
from app.config import CORS_ORIGINS
from app.db import Base, engine
from app.deployments import deployments_router
from app.env_vars import env_vars_router
from app.projects import projects_router

# Ensure tables exist for quick local dev/tests; production uses Alembic migrations.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="DeployEase API",
    version="0.2.0",
    description="Beginner-friendly, security-first PaaS control plane.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(projects_router)
app.include_router(deployments_router)
app.include_router(env_vars_router)


@app.get("/")
def read_root() -> dict[str, str]:
    return {
        "name": "DeployEase API",
        "message": "Hello from DeployEase! Visit /docs for the interactive API docs.",
        "version": "0.2.0",
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import admin_router, auth_router
from app.config import CORS_ORIGINS
from app.deployments import deployments_router
from app.env_vars import env_vars_router
from app.log_scrubber import ScrubbingLogFilter
from app.projects import projects_router

# Scrub tokens, secrets, and query strings from application & access logs (Phase 4).
for _logger_name in ("uvicorn", "uvicorn.access", "uvicorn.error", "app"):
    logging.getLogger(_logger_name).addFilter(ScrubbingLogFilter())

app = FastAPI(
    title="DeployEase API",
    version="0.3.0",
    description="Beginner-friendly, security-first PaaS control plane.",
)


@app.exception_handler(Exception)
async def safe_unhandled_exception(_request: Request, _exc: Exception) -> JSONResponse:
    # Never leak stack traces or internal details to clients.
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Please try again."},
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

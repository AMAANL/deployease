"""Deployments API + WebSocket live build log streaming."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime

import redis
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import BUILD_QUEUE_KEY, LOG_CHANNEL_PREFIX, REDIS_URL
from app.db import SessionLocal, get_db
from app.deploybot import diagnose_logs
from app.env_vars import load_project_env_map, load_project_secret_values
from app.models import Deployment, Project, User
from app.providers.agent_runtime import RuntimeAgentClient
from app.providers.interfaces import ContainerSpec
from app.secrets_vault import redact_secrets
from app.ws_tickets import issue_ws_ticket, redeem_ws_ticket

deployments_router = APIRouter(prefix="/api", tags=["deployments"])
runtime = RuntimeAgentClient()


class DeploymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    status: str
    framework: str | None
    port: int
    image_ref: str | None
    secret_findings_count: int
    container_id: str | None
    live_url: str | None
    build_logs: str
    error_message: str | None
    commit_sha: str | None = None
    duration_seconds: int | None = None
    restart_count: int = 0
    created_at: datetime
    updated_at: datetime


def _get_owned_project(db: Session, project_id: str, user: User) -> Project:
    project = db.get(Project, project_id)
    if project is None or (project.owner_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return project


def _enqueue_build(deployment_id: str) -> bool:
    try:
        client = redis.from_url(REDIS_URL, decode_responses=True)
        client.rpush(BUILD_QUEUE_KEY, json.dumps({"deployment_id": deployment_id}))
        return True
    except redis.RedisError:
        return False


@deployments_router.post(
    "/projects/{project_id}/deployments",
    response_model=DeploymentOut,
    status_code=status.HTTP_201_CREATED,
)
def trigger_deployment(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeploymentOut:
    project = _get_owned_project(db, project_id, user)
    deployment = Deployment(project_id=project.id, status="queued")
    project.status = "queued"
    db.add(deployment)
    db.commit()
    db.refresh(deployment)

    _enqueue_build(deployment.id)
    return DeploymentOut.model_validate(deployment)


@deployments_router.get(
    "/projects/{project_id}/deployments",
    response_model=list[DeploymentOut],
)
def list_deployments(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DeploymentOut]:
    _get_owned_project(db, project_id, user)
    rows = db.scalars(
        select(Deployment)
        .where(Deployment.project_id == project_id)
        .order_by(Deployment.created_at.desc())
    ).all()
    secrets = load_project_secret_values(db, project_id)
    out = []
    for row in rows:
        item = DeploymentOut.model_validate(row)
        item.build_logs = redact_secrets(item.build_logs, secrets)
        out.append(item)
    return out


@deployments_router.get("/deployments/{deployment_id}", response_model=DeploymentOut)
def get_deployment(
    deployment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeploymentOut:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    _get_owned_project(db, deployment.project_id, user)
    secrets = load_project_secret_values(db, deployment.project_id)
    item = DeploymentOut.model_validate(deployment)
    item.build_logs = redact_secrets(item.build_logs, secrets)
    return item


@deployments_router.get("/deployments/{deployment_id}/diagnosis")
def get_deployment_diagnosis(
    deployment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    _get_owned_project(db, deployment.project_id, user)
    secrets = load_project_secret_values(db, deployment.project_id)
    combined = redact_secrets(deployment.build_logs, secrets)
    matches = [m.to_dict() for m in diagnose_logs(combined)]
    return {"tier": 0, "matches": matches}


@deployments_router.get("/deployments/{deployment_id}/runtime-logs")
def get_runtime_logs(
    deployment_id: str,
    tail: int = 100,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, list[str]]:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    _get_owned_project(db, deployment.project_id, user)
    if not deployment.container_id:
        return {"lines": ["[deployease] No running container for this deployment yet."]}
    secrets = load_project_secret_values(db, deployment.project_id)
    raw_lines = runtime.logs(deployment.container_id, tail=min(max(tail, 1), 500))
    return {"lines": [redact_secrets(line, secrets) for line in raw_lines]}


@deployments_router.post("/deployments/{deployment_id}/start")
def start_deployment(
    deployment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    project = _get_owned_project(db, deployment.project_id, user)
    if not deployment.image_ref:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No built image available to start yet.",
        )
    env = load_project_env_map(db, project.id)
    status_res = runtime.deploy(
        ContainerSpec(name=project.slug, image=deployment.image_ref, port=deployment.port, env=env)
    )
    deployment.status = "running" if status_res.state == "awake" else "failed"
    deployment.live_url = status_res.endpoint
    deployment.container_id = f"de-app-{project.slug}" if status_res.state == "awake" else None
    project.status = deployment.status
    db.commit()
    return {"status": deployment.status, "live_url": deployment.live_url or ""}


@deployments_router.post("/deployments/{deployment_id}/redeploy", response_model=DeploymentOut)
def redeploy_deployment(
    deployment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeploymentOut:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    project = _get_owned_project(db, deployment.project_id, user)
    new_dep = Deployment(project_id=project.id, status="queued")
    project.status = "queued"
    db.add(new_dep)
    db.commit()
    db.refresh(new_dep)
    _enqueue_build(new_dep.id)
    return DeploymentOut.model_validate(new_dep)


@deployments_router.post("/deployments/{deployment_id}/rollback", response_model=DeploymentOut)
def rollback_to_deployment(
    deployment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeploymentOut:
    source = db.get(Deployment, deployment_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    project = _get_owned_project(db, source.project_id, user)
    if not source.image_ref or source.status not in {"built", "running", "stopped"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can only roll back to a previous successful build with an image tag.",
        )

    rolled = Deployment(
        project_id=project.id,
        status="running",
        framework=source.framework,
        port=source.port,
        image_ref=source.image_ref,
        commit_sha=source.commit_sha,
        live_url=f"http://{project.slug}.localtest.me",
        build_logs=f"[deployease] Rolled back to image {source.image_ref}.",
    )
    project.status = "running"
    db.add(rolled)
    db.commit()
    db.refresh(rolled)
    return DeploymentOut.model_validate(rolled)


@deployments_router.post("/deployments/{deployment_id}/stop")
def stop_deployment(
    deployment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    project = _get_owned_project(db, deployment.project_id, user)
    if deployment.container_id:
        runtime.stop(deployment.container_id)
    deployment.status = "stopped"
    project.status = "stopped"
    db.commit()
    return {"status": "stopped"}


@deployments_router.post("/deployments/{deployment_id}/restart")
def restart_deployment(
    deployment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    project = _get_owned_project(db, deployment.project_id, user)
    if deployment.container_id:
        result = runtime.restart(deployment.container_id)
        deployment.status = "running" if result.state == "awake" else "failed"
        project.status = deployment.status
        db.commit()
    return {"status": deployment.status}


@deployments_router.post("/deployments/{deployment_id}/ws-ticket")
def create_ws_ticket(
    deployment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deployment not found.")
    _get_owned_project(db, deployment.project_id, user)
    ticket = issue_ws_ticket(user.id, deployment.id)
    return {"ticket": ticket, "expires_in_seconds": 30}


@deployments_router.websocket("/ws/deployments/{deployment_id}/logs")
async def stream_deployment_logs(
    websocket: WebSocket, deployment_id: str, ticket: str = ""
) -> None:
    # Old JWT query-param form (?token=...) is explicitly rejected (Phase 4).
    if "token" in websocket.query_params or not ticket:
        await websocket.close(code=4401)
        return

    user_id = redeem_ws_ticket(ticket, deployment_id)
    if not user_id:
        await websocket.close(code=4401)
        return

    with SessionLocal() as db:
        user = db.get(User, user_id)
        deployment = db.get(Deployment, deployment_id)
        if user is None or deployment is None:
            await websocket.close(code=4404)
            return
        project = db.get(Project, deployment.project_id)
        if project is None or (project.owner_id != user.id and user.role != "admin"):
            await websocket.close(code=4403)
            return
        existing_logs = deployment.build_logs

    await websocket.accept()
    if existing_logs:
        for line in existing_logs.splitlines():
            await websocket.send_text(line)

    try:
        client = redis.from_url(REDIS_URL, decode_responses=True)
        pubsub = client.pubsub()
        pubsub.subscribe(f"{LOG_CHANNEL_PREFIX}{deployment_id}")
        while True:
            message = pubsub.get_message(ignore_subscribe_messages=True, timeout=0.5)
            if message and message.get("data"):
                data = str(message["data"])
                if data == "[deployease] __EOF__":
                    break
                await websocket.send_text(data)
            await asyncio.sleep(0.1)
    except (WebSocketDisconnect, redis.RedisError):
        pass
    finally:
        try:
            pubsub.close()
        except Exception:
            pass

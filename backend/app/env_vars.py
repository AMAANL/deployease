"""Encrypted per-project environment variables API (values never returned after save)."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import EnvVar, Project, User
from app.secrets_vault import decrypt_secret, encrypt_secret, mask_secret

env_vars_router = APIRouter(prefix="/api/projects/{project_id}/env-vars", tags=["env-vars"])

ENV_KEY_RE = re.compile(r"^[A-Z_][A-Z0-9_]{0,99}$")


class EnvVarUpsert(BaseModel):
    key: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=4096)


class EnvVarMaskedOut(BaseModel):
    id: str
    key: str
    value: str  # Always masked!
    updated_at: datetime


def _get_owned_project(db: Session, project_id: str, user: User) -> Project:
    project = db.get(Project, project_id)
    if project is None or (project.owner_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return project


def load_project_env_map(db: Session, project_id: str) -> dict[str, str]:
    """Decrypt env vars internally for container runtime injection only (never return to API)."""
    rows = db.scalars(select(EnvVar).where(EnvVar.project_id == project_id)).all()
    env: dict[str, str] = {}
    for row in rows:
        try:
            env[row.key] = decrypt_secret(row.encrypted_value)
        except ValueError:
            continue
    return env


def load_project_secret_values(db: Session, project_id: str) -> list[str]:
    return list(load_project_env_map(db, project_id).values())


@env_vars_router.get("", response_model=list[EnvVarMaskedOut])
def list_env_vars(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EnvVarMaskedOut]:
    _get_owned_project(db, project_id, user)
    rows = db.scalars(
        select(EnvVar).where(EnvVar.project_id == project_id).order_by(EnvVar.key.asc())
    ).all()
    return [
        EnvVarMaskedOut(id=row.id, key=row.key, value=mask_secret(), updated_at=row.updated_at)
        for row in rows
    ]


@env_vars_router.put("", response_model=EnvVarMaskedOut)
def upsert_env_var(
    project_id: str,
    body: EnvVarUpsert,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EnvVarMaskedOut:
    _get_owned_project(db, project_id, user)
    key = body.key.strip().upper()
    if not ENV_KEY_RE.match(key):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Env var name must use UPPER_SNAKE_CASE (e.g. API_KEY or PORT).",
        )

    existing = db.scalar(
        select(EnvVar).where(EnvVar.project_id == project_id, EnvVar.key == key)
    )
    encrypted = encrypt_secret(body.value)
    now = datetime.now(UTC)
    if existing is None:
        row = EnvVar(project_id=project_id, key=key, encrypted_value=encrypted, updated_at=now)
        db.add(row)
    else:
        row = existing
        row.encrypted_value = encrypted
        row.updated_at = now

    db.commit()
    db.refresh(row)
    return EnvVarMaskedOut(id=row.id, key=row.key, value=mask_secret(), updated_at=row.updated_at)


@env_vars_router.delete("/{env_id}")
def delete_env_var(
    project_id: str,
    env_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _get_owned_project(db, project_id, user)
    row = db.get(EnvVar, env_id)
    if row is None or row.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Env var not found.")
    db.delete(row)
    db.commit()
    return {"message": f"Deleted {row.key}."}

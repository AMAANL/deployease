import ipaddress
import re
from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.dockerfile_gen import validate_start_command
from app.models import Project, Quota, User
from app.providers.agent_runtime import RuntimeAgentClient
from app.root_dir import normalize_root_directory

projects_router = APIRouter(prefix="/api/projects", tags=["projects"])

ALLOWED_GITHUB_HOSTS = {"github.com", "www.github.com"}
INTERNAL_SUFFIXES = (".local", ".internal", ".localhost", ".lan", ".home", ".arpa")
REPO_PATH_RE = re.compile(r"^/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?/?$")
SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")
BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")
DEFAULT_MAX_PROJECTS = 3


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    repo_url: str = Field(min_length=1, max_length=500)
    branch: str = Field(default="main", min_length=1, max_length=100)
    root_directory: str = Field(default="/", max_length=200)
    start_command_override: str | None = Field(default=None, max_length=200)
    sleep_policy: Literal["smart", "always-on", "sleep-5m", "sleep-15m"] = "smart"
    isolation_level: Literal["strongest-available", "L1", "L2", "L3"] = "strongest-available"


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    name: str
    slug: str
    repo_url: str
    branch: str
    root_directory: str = "/"
    start_command_override: str | None = None
    status: str
    sleep_policy: str
    isolation_level: str
    created_at: datetime


class QuotaOut(BaseModel):
    used: int
    max_projects: int


def validate_github_repo_url(raw_url: str) -> str:
    """Allow only public https://github.com/<owner>/<repo> URLs (SSRF defense)."""
    url = raw_url.strip()
    if any(ch.isspace() for ch in url):
        raise ValueError("Repository URL must not contain spaces.")

    parsed = urlparse(url)
    if parsed.scheme.lower() != "https":
        raise ValueError(
            "Only secure https:// GitHub links are supported right now (no http:// or file://)."
        )

    if parsed.username or parsed.password:
        raise ValueError("Repository URL must not include a username or password.")

    if parsed.query or parsed.fragment:
        raise ValueError("Please paste the plain repository URL without query parameters.")

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname:
        raise ValueError("Please enter a valid GitHub repository URL.")

    if hostname == "localhost" or hostname.endswith(INTERNAL_SUFFIXES):
        raise ValueError("Local or internal network addresses are blocked for security.")

    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        raise ValueError("Direct IP addresses are blocked for security. Use a github.com URL.")

    if hostname not in ALLOWED_GITHUB_HOSTS:
        raise ValueError(
            "Only public github.com repository URLs are allowed right now "
            "(example: https://github.com/owner/repo)."
        )

    if not REPO_PATH_RE.match(parsed.path):
        raise ValueError(
            "Please include both the owner and repository name "
            "(example: https://github.com/owner/repo)."
        )

    if ".." in parsed.path.split("/"):
        raise ValueError("Invalid repository path.")

    clean_path = parsed.path.rstrip("/")
    if clean_path.endswith(".git"):
        clean_path = clean_path[:-4]
    return f"https://github.com{clean_path}"


def make_slug(name: str) -> str:
    slug = SLUG_CLEAN_RE.sub("-", name.strip().lower()).strip("-")
    return slug[:60] or "project"


def _get_or_create_quota(db: Session, user_id: str) -> Quota:
    quota = db.scalar(select(Quota).where(Quota.user_id == user_id))
    if quota is None:
        quota = Quota(user_id=user_id, max_projects=DEFAULT_MAX_PROJECTS)
        db.add(quota)
        db.flush()
    return quota


def _unique_slug(db: Session, owner_id: str, base_slug: str) -> str:
    existing = set(
        db.scalars(select(Project.slug).where(Project.owner_id == owner_id)).all()
    )
    if base_slug not in existing:
        return base_slug
    idx = 2
    while f"{base_slug}-{idx}" in existing:
        idx += 1
    return f"{base_slug}-{idx}"


@projects_router.get("/quota", response_model=QuotaOut)
def get_project_quota(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuotaOut:
    quota = _get_or_create_quota(db, user.id)
    used = db.scalar(
        select(func.count()).select_from(Project).where(Project.owner_id == user.id)
    ) or 0
    db.commit()
    return QuotaOut(used=used, max_projects=quota.max_projects)


@projects_router.get("", response_model=list[ProjectOut])
def list_projects(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectOut]:
    rows = db.scalars(
        select(Project)
        .where(Project.owner_id == user.id)
        .order_by(Project.created_at.desc())
    ).all()
    return [ProjectOut.model_validate(row) for row in rows]


@projects_router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    try:
        clean_repo_url = validate_github_repo_url(body.repo_url)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    clean_branch = body.branch.strip()
    if not BRANCH_RE.match(clean_branch) or ".." in clean_branch:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Branch name contains invalid characters.",
        )

    try:
        clean_root_dir = normalize_root_directory(body.root_directory)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    clean_start_cmd: str | None = None
    if body.start_command_override and body.start_command_override.strip():
        try:
            validate_start_command(body.start_command_override)
            clean_start_cmd = body.start_command_override.strip()
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    quota = _get_or_create_quota(db, user.id)
    used = db.scalar(
        select(func.count()).select_from(Project).where(Project.owner_id == user.id)
    ) or 0
    if used >= quota.max_projects:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"You have reached your free limit of {quota.max_projects} projects. "
                "Delete an unused project to create a new one."
            ),
        )

    project = Project(
        owner_id=user.id,
        name=body.name.strip(),
        slug=_unique_slug(db, user.id, make_slug(body.name)),
        repo_url=clean_repo_url,
        branch=clean_branch,
        root_directory=clean_root_dir,
        start_command_override=clean_start_cmd,
        status="not_deployed",
        sleep_policy=body.sleep_policy,
        isolation_level=body.isolation_level,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectOut.model_validate(project)


@projects_router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    project = db.get(Project, project_id)
    if project is None or (project.owner_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return ProjectOut.model_validate(project)


@projects_router.delete("/{project_id}")
def delete_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    project = db.get(Project, project_id)
    if project is None or (project.owner_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    RuntimeAgentClient().remove(project.slug)
    db.delete(project)
    db.commit()
    return {"message": f"Deleted project '{project.name}'."}

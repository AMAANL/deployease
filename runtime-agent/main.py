"""DeployEase runtime-agent: the ONLY service allowed to talk to Docker socket.

Exposes a narrow, authenticated, strictly validated HTTP API over an internal network.
Rejects unknown fields, forbidden options (privileged, host mounts, host network, non-local
registries, absurd resource limits), and ALWAYS enforces L1 container hardening itself.
No shell commands are ever executed.
"""

from __future__ import annotations

import hmac
import os
import re
from typing import Any

import docker
from docker.errors import APIError, ImageNotFound, NotFound
from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_REGISTRY_PREFIX = os.getenv("ALLOWED_REGISTRY_PREFIX", "registry:5000/")
PULL_REGISTRY_HOST = os.getenv("PULL_REGISTRY_HOST", "localhost:5001")
PROXY_NETWORK = os.getenv("PROXY_NETWORK", "deployease_proxy-net")
HOST_DOMAIN = os.getenv("HOST_DOMAIN", "localtest.me")
AGENT_SECRET = os.getenv("RUNTIME_AGENT_SECRET", "")

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,59}$")
IMAGE_RE = re.compile(r"^registry:5000/[a-z0-9][a-z0-9._/-]*:[A-Za-z0-9._-]+$")
ENV_KEY_RE = re.compile(r"^[A-Z_][A-Z0-9_]{0,99}$")

# Fixed L1 hardening constants — callers CANNOT override these.
HARDENED_USER = "10001:10001"
HARDENED_PIDS_LIMIT = 64
HARDENED_TMPFS = {"/tmp": "rw,noexec,nosuid,size=64m"}
HARDENED_CAP_DROP = ["ALL"]
HARDENED_SECURITY_OPT = ["no-new-privileges:true"]

app = FastAPI(title="DeployEase Runtime Agent", version="0.1.0")


class DeploySpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    image: str = Field(min_length=1, max_length=255)
    port: int = Field(ge=1024, le=65535)
    env: dict[str, str] = Field(default_factory=dict)
    memory_limit_mb: int = Field(default=256, ge=64, le=512)
    cpu_limit: float = Field(default=0.5, ge=0.1, le=2.0)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not SLUG_RE.match(v):
            raise ValueError("name must be lowercase letters, digits, and hyphens only.")
        return v

    @field_validator("image")
    @classmethod
    def validate_image(cls, v: str) -> str:
        if ".." in v or not v.startswith(ALLOWED_REGISTRY_PREFIX) or not IMAGE_RE.match(v):
            raise ValueError(
                f"image must come from the local registry ({ALLOWED_REGISTRY_PREFIX}<name>:<tag>)."
            )
        return v

    @field_validator("env")
    @classmethod
    def validate_env(cls, v: dict[str, str]) -> dict[str, str]:
        if len(v) > 64:
            raise ValueError("Too many environment variables (max 64).")
        for key, val in v.items():
            if not ENV_KEY_RE.match(key):
                raise ValueError(f"Invalid env var key: {key}")
            if len(val) > 4096:
                raise ValueError(f"Env var value too large for key: {key}")
        return v


def verify_secret(x_agent_secret: str = Header(default="")) -> None:
    if not AGENT_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RUNTIME_AGENT_SECRET is not configured.",
        )
    if not hmac.compare_digest(x_agent_secret, AGENT_SECRET):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid agent credentials.",
        )


def _docker_client() -> docker.DockerClient:
    return docker.from_env()


def _container_name(app_id: str) -> str:
    if not SLUG_RE.match(app_id):
        raise HTTPException(status_code=400, detail="Invalid app identifier.")
    return f"de-app-{app_id}"


def _project_network_name(slug: str) -> str:
    return f"deployease-app-{slug}"


def _ensure_network(client: docker.DockerClient, name: str) -> Any:
    try:
        return client.networks.get(name)
    except NotFound:
        return client.networks.create(name, driver="bridge", internal=False)


def build_docker_kwargs(spec: DeploySpec) -> dict[str, Any]:
    """Pure function returning docker-py kwargs with mandatory L1 hardening."""
    hostname = f"{spec.name}.{HOST_DOMAIN}"
    router = f"de-{spec.name}"
    env_with_port = {**spec.env, "PORT": str(spec.port)}
    return {
        "image": spec.image,
        "name": f"de-app-{spec.name}",
        "detach": True,
        "environment": env_with_port,
        "network": _project_network_name(spec.name),
        # Mandatory L1 hardening (cannot be disabled by caller)
        "user": HARDENED_USER,
        "read_only": True,
        "tmpfs": HARDENED_TMPFS,
        "cap_drop": HARDENED_CAP_DROP,
        "security_opt": HARDENED_SECURITY_OPT,
        "privileged": False,
        "mem_limit": f"{spec.memory_limit_mb}m",
        "memswap_limit": f"{spec.memory_limit_mb}m",
        "nano_cpus": int(spec.cpu_limit * 1_000_000_000),
        "pids_limit": HARDENED_PIDS_LIMIT,
        "labels": {
            "traefik.enable": "true",
            f"traefik.http.routers.{router}.rule": f"Host(`{hostname}`)",
            f"traefik.http.routers.{router}.entrypoints": "web",
            f"traefik.http.services.{router}.loadbalancer.server.port": str(spec.port),
            "traefik.docker.network": PROXY_NETWORK,
            "deployease.managed": "true",
            "deployease.app": spec.name,
            "deployease.healthcheck.path": "/health",
            "deployease.healthcheck.count_as_traffic": "false",
        },
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/deploy", dependencies=[Depends(verify_secret)])
def deploy(spec: DeploySpec) -> dict[str, str]:
    client = _docker_client()
    app_net_name = _project_network_name(spec.name)
    _ensure_network(client, app_net_name)

    cname = f"de-app-{spec.name}"
    try:
        old = client.containers.get(cname)
        old.remove(force=True)
    except NotFound:
        pass

    pull_ref = spec.image.replace("registry:5000/", f"{PULL_REGISTRY_HOST}/", 1)
    try:
        client.images.pull(pull_ref)
    except (ImageNotFound, APIError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not pull image from local registry: {exc}",
        ) from exc

    kwargs = build_docker_kwargs(spec)
    kwargs["image"] = pull_ref
    try:
        container = client.containers.run(**kwargs)
        # Attach to Traefik proxy network for ingress only
        try:
            proxy_net = client.networks.get(PROXY_NETWORK)
            proxy_net.connect(container)
        except NotFound:
            pass
    except APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start container: {exc}",
        ) from exc

    return {
        "state": "awake",
        "container_id": container.id,
        "container_name": cname,
        "endpoint": f"http://{spec.name}.{HOST_DOMAIN}",
    }


@app.post("/apps/{app_id}/stop", dependencies=[Depends(verify_secret)])
def stop_app(app_id: str) -> dict[str, str]:
    cname = _container_name(app_id)
    client = _docker_client()
    try:
        c = client.containers.get(cname)
        c.stop(timeout=10)
        return {"state": "stopped", "container_name": cname}
    except NotFound:
        return {"state": "stopped", "container_name": cname}


@app.post("/apps/{app_id}/start", dependencies=[Depends(verify_secret)])
def start_app(app_id: str) -> dict[str, str]:
    cname = _container_name(app_id)
    client = _docker_client()
    try:
        c = client.containers.get(cname)
        c.start()
        return {"state": "awake", "container_name": cname}
    except NotFound as exc:
        raise HTTPException(status_code=404, detail="Container not found.") from exc


@app.post("/apps/{app_id}/restart", dependencies=[Depends(verify_secret)])
def restart_app(app_id: str) -> dict[str, str]:
    cname = _container_name(app_id)
    client = _docker_client()
    try:
        c = client.containers.get(cname)
        c.restart(timeout=10)
        return {"state": "awake", "container_name": cname}
    except NotFound as exc:
        raise HTTPException(status_code=404, detail="Container not found.") from exc


@app.delete("/apps/{app_id}", dependencies=[Depends(verify_secret)])
def remove_app(app_id: str) -> dict[str, str]:
    cname = _container_name(app_id)
    client = _docker_client()
    try:
        c = client.containers.get(cname)
        c.remove(force=True)
    except NotFound:
        pass
    try:
        net = client.networks.get(_project_network_name(app_id))
        net.remove()
    except (NotFound, APIError):
        pass
    return {"state": "removed", "container_name": cname}


@app.get("/apps/{app_id}/status", dependencies=[Depends(verify_secret)])
def app_status(app_id: str) -> dict[str, str]:
    cname = _container_name(app_id)
    client = _docker_client()
    try:
        c = client.containers.get(cname)
        mapping = {"running": "awake", "paused": "frozen", "exited": "stopped", "dead": "failed"}
        return {"state": mapping.get(c.status, c.status), "raw_status": c.status}
    except NotFound:
        return {"state": "stopped", "raw_status": "missing"}


@app.get("/apps/{app_id}/logs", dependencies=[Depends(verify_secret)])
def app_logs(app_id: str, tail: int = 100) -> dict[str, list[str]]:
    cname = _container_name(app_id)
    tail_capped = min(max(tail, 1), 500)
    client = _docker_client()
    try:
        c = client.containers.get(cname)
        out = c.logs(tail=tail_capped, stdout=True, stderr=True).decode("utf-8", errors="replace")
        return {"lines": out.splitlines()}
    except NotFound:
        return {"lines": ["[deployease] Container not found."]}


@app.get("/apps/{app_id}/stats", dependencies=[Depends(verify_secret)])
def app_stats(app_id: str) -> dict[str, Any]:
    cname = _container_name(app_id)
    client = _docker_client()
    try:
        c = client.containers.get(cname)
        stats = c.stats(stream=False)
        mem = stats.get("memory_stats", {})
        pids = stats.get("pids_stats", {}).get("current", 0)
        return {
            "memory_usage_bytes": mem.get("usage", 0),
            "memory_limit_bytes": mem.get("limit", 0),
            "pids": pids,
        }
    except NotFound:
        return {}

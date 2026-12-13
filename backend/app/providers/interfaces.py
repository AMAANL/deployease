"""Provider interfaces (contracts only) so free services can be swapped later.

No concrete implementations live here yet — each provider will be implemented
in the week that introduces it (see docs/ROADMAP.md and docs/ARCHITECTURE.md).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ContainerSpec:
    name: str
    image: str
    port: int
    env: dict[str, str]
    memory_limit_mb: int = 256
    cpu_limit: float = 0.5
    isolation_level: str = "L1"  # L1 (hardened), L2 (gVisor), L3 (microVM)


@dataclass(frozen=True)
class RuntimeStatus:
    state: str  # awake | frozen | stopped | failed
    endpoint: str | None = None
    message: str = ""


class RuntimeProvider(Protocol):
    """Runs, pauses, stops, and inspects user apps (e.g., Docker, k3s)."""

    def deploy(self, spec: ContainerSpec) -> RuntimeStatus: ...

    def freeze(self, app_id: str) -> RuntimeStatus: ...

    def wake(self, app_id: str) -> RuntimeStatus: ...

    def stop(self, app_id: str) -> RuntimeStatus: ...

    def status(self, app_id: str) -> RuntimeStatus: ...

    def logs(self, app_id: str, tail: int = 100) -> list[str]: ...


class LLMProvider(Protocol):
    """Optional AI backend for DeployBot (e.g., Gemini free tier, Groq, Ollama)."""

    def complete_json(self, system_prompt: str, user_payload: str) -> dict[str, Any]: ...


class StorageProvider(Protocol):
    """Stores build artifacts, logs, and SBOM files (local disk or free object store)."""

    def put(self, key: str, data: bytes) -> str: ...

    def get(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...


class DnsProvider(Protocol):
    """Maps a project subdomain to a live host (e.g., localtest.me, Cloudflare Tunnel)."""

    def bind(self, subdomain: str, target: str) -> str: ...

    def unbind(self, subdomain: str) -> None: ...

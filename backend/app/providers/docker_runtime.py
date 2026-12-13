"""DockerRuntime: L1 hardened container adapter implementing RuntimeProvider."""

from __future__ import annotations

import json
import subprocess

from app.config import MAX_CRASH_RESTARTS, RESTART_BACKOFF_SECONDS
from app.providers.interfaces import ContainerSpec, RuntimeStatus

DEFAULT_PIDS_LIMIT = 64
DEFAULT_TMPFS_SIZE_MB = 64
DEFAULT_NON_ROOT_UID_GID = "10001:10001"


def next_crash_restart_delay(restart_count: int) -> int | None:
    """Return backoff seconds before next auto-restart, or None if in a crash loop."""
    if restart_count >= MAX_CRASH_RESTARTS:
        return None
    idx = min(restart_count, len(RESTART_BACKOFF_SECONDS) - 1)
    return RESTART_BACKOFF_SECONDS[idx]


def project_network_name(slug: str) -> str:
    return f"deployease-app-{slug}"


def build_hardened_run_command(
    spec: ContainerSpec,
    *,
    host_domain: str = "localtest.me",
    pids_limit: int = DEFAULT_PIDS_LIMIT,
    tmpfs_size_mb: int = DEFAULT_TMPFS_SIZE_MB,
    user: str = DEFAULT_NON_ROOT_UID_GID,
) -> list[str]:
    """Construct a `docker run` command with L1 hardening defaults and Traefik labels."""
    network = project_network_name(spec.name)
    hostname = f"{spec.name}.{host_domain}"
    router_name = f"de-{spec.name}"

    cmd = [
        "docker",
        "run",
        "-d",
        "--name",
        f"de-app-{spec.name}",
        "--network",
        network,
        # L1 hardening flags
        "--user",
        user,
        "--read-only",
        "--tmpfs",
        f"/tmp:rw,noexec,nosuid,size={tmpfs_size_mb}m",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--memory",
        f"{spec.memory_limit_mb}m",
        "--memory-swap",
        f"{spec.memory_limit_mb}m",
        "--cpus",
        str(spec.cpu_limit),
        "--pids-limit",
        str(pids_limit),
        # Labels for Traefik routing + health check identification
        "--label",
        "traefik.enable=true",
        "--label",
        f"traefik.http.routers.{router_name}.rule=Host(`{hostname}`)",
        "--label",
        f"traefik.http.routers.{router_name}.entrypoints=web",
        "--label",
        f"traefik.http.services.{router_name}.loadbalancer.server.port={spec.port}",
        "--label",
        "deployease.managed=true",
        "--label",
        "deployease.healthcheck.path=/health",
        "--label",
        "deployease.healthcheck.count_as_traffic=false",
    ]

    for key, value in spec.env.items():
        cmd.extend(["-e", f"{key}={value}"])

    cmd.append(spec.image)
    return cmd


class DockerRuntime:
    """Runs user apps as L1-hardened Docker containers with isolated networks."""

    def _run(self, cmd: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)

    def ensure_network(self, slug: str) -> str:
        name = project_network_name(slug)
        inspect = self._run(["docker", "network", "inspect", name])
        if inspect.returncode != 0:
            self._run(["docker", "network", "create", "--driver", "bridge", name])
        return name

    def deploy(self, spec: ContainerSpec) -> RuntimeStatus:
        self.ensure_network(spec.name)
        container_name = f"de-app-{spec.name}"
        self._run(["docker", "rm", "-f", container_name])

        cmd = build_hardened_run_command(spec)
        proc = self._run(cmd, timeout=60)
        if proc.returncode != 0:
            return RuntimeStatus(state="failed", message=proc.stderr.strip() or "Container failed")

        return RuntimeStatus(
            state="awake",
            endpoint=f"http://{spec.name}.localtest.me",
            message=proc.stdout.strip(),
        )

    def freeze(self, app_id: str) -> RuntimeStatus:
        proc = self._run(["docker", "pause", app_id])
        if proc.returncode != 0:
            return RuntimeStatus(state="failed", message=proc.stderr.strip())
        return RuntimeStatus(state="frozen", message="Container paused.")

    def wake(self, app_id: str) -> RuntimeStatus:
        proc = self._run(["docker", "unpause", app_id])
        if proc.returncode != 0:
            return RuntimeStatus(state="failed", message=proc.stderr.strip())
        return RuntimeStatus(state="awake", message="Container resumed.")

    def stop(self, app_id: str) -> RuntimeStatus:
        proc = self._run(["docker", "stop", "--time", "10", app_id])
        if proc.returncode != 0:
            return RuntimeStatus(state="failed", message=proc.stderr.strip())
        return RuntimeStatus(state="stopped", message="Container stopped.")

    def restart(self, app_id: str) -> RuntimeStatus:
        proc = self._run(["docker", "restart", app_id])
        if proc.returncode != 0:
            return RuntimeStatus(state="failed", message=proc.stderr.strip())
        return RuntimeStatus(state="awake", message="Container restarted.")

    def remove(self, app_id: str) -> RuntimeStatus:
        proc = self._run(["docker", "rm", "-f", app_id])
        if proc.returncode != 0:
            return RuntimeStatus(state="failed", message=proc.stderr.strip())
        return RuntimeStatus(state="stopped", message="Container removed.")

    def status(self, app_id: str) -> RuntimeStatus:
        proc = self._run(["docker", "inspect", app_id, "--format", "{{.State.Status}}"])
        if proc.returncode != 0:
            return RuntimeStatus(state="stopped", message="Container not found.")
        raw = proc.stdout.strip()
        mapping = {"running": "awake", "paused": "frozen", "exited": "stopped", "dead": "failed"}
        return RuntimeStatus(state=mapping.get(raw, raw), message=raw)

    def logs(self, app_id: str, tail: int = 100) -> list[str]:
        proc = self._run(["docker", "logs", "--tail", str(tail), app_id])
        if proc.returncode != 0:
            return [f"[deployease] Unable to read logs: {proc.stderr.strip()}"]
        combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
        return combined.splitlines()

    def stats(self, app_id: str) -> dict[str, str]:
        proc = self._run(["docker", "stats", "--no-stream", "--format", "{{json .}}", app_id])
        if proc.returncode != 0 or not proc.stdout.strip():
            return {}
        try:
            data = json.loads(proc.stdout.strip())
            return {
                "cpu_percent": str(data.get("CPUPerc", "0%")),
                "memory_usage": str(data.get("MemUsage", "0B / 0B")),
                "pids": str(data.get("PIDs", "0")),
            }
        except json.JSONDecodeError:
            return {}

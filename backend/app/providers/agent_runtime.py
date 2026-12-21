"""RuntimeAgentClient: talks to the narrow runtime-agent over internal runtime-net.

Backend and worker NEVER mount /var/run/docker.sock.
"""

from __future__ import annotations

import httpx

from app.config import RUNTIME_AGENT_SECRET, RUNTIME_AGENT_URL
from app.providers.interfaces import ContainerSpec, RuntimeStatus


class RuntimeAgentClient:
    """HTTP client implementing RuntimeProvider against runtime-agent."""

    def __init__(
        self,
        base_url: str = RUNTIME_AGENT_URL,
        secret: str = RUNTIME_AGENT_SECRET,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.secret = secret
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"X-Agent-Secret": self.secret}

    def deploy(self, spec: ContainerSpec) -> RuntimeStatus:
        payload = {
            "name": spec.name,
            "image": spec.image,
            "port": spec.port,
            "env": spec.env,
            "memory_limit_mb": spec.memory_limit_mb,
            "cpu_limit": spec.cpu_limit,
        }
        try:
            res = httpx.post(
                f"{self.base_url}/deploy",
                json=payload,
                headers=self._headers(),
                timeout=self.timeout,
            )
        except httpx.HTTPError as exc:
            return RuntimeStatus(state="failed", message=f"Runtime agent unreachable: {exc}")

        if res.status_code != 200:
            try:
                detail = res.json().get("detail", res.text)
            except Exception:
                detail = res.text
            return RuntimeStatus(state="failed", message=f"Runtime agent rejected spec: {detail}")

        data = res.json()
        return RuntimeStatus(
            state=data.get("state", "awake"),
            endpoint=data.get("endpoint"),
            message=data.get("container_name", ""),
        )

    def freeze(self, app_id: str) -> RuntimeStatus:
        return RuntimeStatus(state="failed", message="Freeze/wake arrives in Week 13.")

    def wake(self, app_id: str) -> RuntimeStatus:
        return self.start(app_id)

    def stop(self, app_id: str) -> RuntimeStatus:
        try:
            res = httpx.post(
                f"{self.base_url}/apps/{app_id}/stop",
                headers=self._headers(),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return RuntimeStatus(state="stopped", message="Container stopped.")
            return RuntimeStatus(state="failed", message=res.text)
        except httpx.HTTPError as exc:
            return RuntimeStatus(state="failed", message=f"Runtime agent unreachable: {exc}")

    def start(self, app_id: str) -> RuntimeStatus:
        try:
            res = httpx.post(
                f"{self.base_url}/apps/{app_id}/start",
                headers=self._headers(),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return RuntimeStatus(state="awake", message="Container started.")
            return RuntimeStatus(state="failed", message=res.text)
        except httpx.HTTPError as exc:
            return RuntimeStatus(state="failed", message=f"Runtime agent unreachable: {exc}")

    def restart(self, app_id: str) -> RuntimeStatus:
        try:
            res = httpx.post(
                f"{self.base_url}/apps/{app_id}/restart",
                headers=self._headers(),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return RuntimeStatus(state="awake", message="Container restarted.")
            return RuntimeStatus(state="failed", message=res.text)
        except httpx.HTTPError as exc:
            return RuntimeStatus(state="failed", message=f"Runtime agent unreachable: {exc}")

    def remove(self, app_id: str) -> RuntimeStatus:
        try:
            res = httpx.delete(
                f"{self.base_url}/apps/{app_id}",
                headers=self._headers(),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return RuntimeStatus(state="stopped", message="Container removed.")
            return RuntimeStatus(state="failed", message=res.text)
        except httpx.HTTPError as exc:
            return RuntimeStatus(state="failed", message=f"Runtime agent unreachable: {exc}")

    def status(self, app_id: str) -> RuntimeStatus:
        try:
            res = httpx.get(
                f"{self.base_url}/apps/{app_id}/status",
                headers=self._headers(),
                timeout=15.0,
            )
            if res.status_code == 200:
                data = res.json()
                return RuntimeStatus(
                    state=data.get("state", "stopped"),
                    message=data.get("raw_status", ""),
                )
            return RuntimeStatus(state="stopped", message=res.text)
        except httpx.HTTPError:
            return RuntimeStatus(state="stopped", message="Runtime agent unreachable.")

    def logs(self, app_id: str, tail: int = 100) -> list[str]:
        try:
            res = httpx.get(
                f"{self.base_url}/apps/{app_id}/logs",
                params={"tail": tail},
                headers=self._headers(),
                timeout=15.0,
            )
            if res.status_code == 200:
                return list(res.json().get("lines", []))
            return [f"[deployease] Could not read runtime logs: {res.text}"]
        except httpx.HTTPError as exc:
            return [f"[deployease] Runtime agent unreachable: {exc}"]

    def stats(self, app_id: str) -> dict[str, object]:
        try:
            res = httpx.get(
                f"{self.base_url}/apps/{app_id}/stats",
                headers=self._headers(),
                timeout=15.0,
            )
            if res.status_code == 200:
                return dict(res.json())
        except httpx.HTTPError:
            pass
        return {}

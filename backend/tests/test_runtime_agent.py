"""Tests proving runtime-agent rejects forbidden options and forces L1 hardening."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from pydantic import ValidationError

AGENT_PATH = Path(__file__).resolve().parents[2] / "runtime-agent" / "main.py"


def _load_agent():
    spec = importlib.util.spec_from_file_location("runtime_agent_main", AGENT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_valid_spec_forces_l1_hardening() -> None:
    agent = _load_agent()
    spec = agent.DeploySpec(
        name="demo-app",
        image="registry:5000/demo-app:abc123",
        port=3000,
        env={"NODE_ENV": "production"},
        memory_limit_mb=256,
        cpu_limit=0.5,
    )
    kwargs = agent.build_docker_kwargs(spec)
    assert kwargs["user"] == "10001:10001"
    assert kwargs["read_only"] is True
    assert kwargs["privileged"] is False
    assert kwargs["cap_drop"] == ["ALL"]
    assert kwargs["security_opt"] == ["no-new-privileges:true"]
    assert kwargs["pids_limit"] == 64
    assert kwargs["mem_limit"] == "256m"
    assert kwargs["memswap_limit"] == "256m"
    assert "volumes" not in kwargs
    assert "network_mode" not in kwargs


@pytest.mark.parametrize(
    "bad_payload",
    [
        # Forbidden extra fields (smuggled Docker options)
        {
            "name": "evil",
            "image": "registry:5000/evil:1",
            "port": 3000,
            "privileged": True,
        },
        {
            "name": "evil",
            "image": "registry:5000/evil:1",
            "port": 3000,
            "volumes": {"/var/run/docker.sock": {"bind": "/var/run/docker.sock"}},
        },
        {
            "name": "evil",
            "image": "registry:5000/evil:1",
            "port": 3000,
            "network_mode": "host",
        },
        # Non-local registry image
        {"name": "evil", "image": "docker.io/library/alpine:latest", "port": 3000},
        {"name": "evil", "image": "registry:5000/../evil:1", "port": 3000},
        # Absurd resource limits
        {"name": "evil", "image": "registry:5000/evil:1", "port": 3000, "memory_limit_mb": 65536},
        {"name": "evil", "image": "registry:5000/evil:1", "port": 3000, "cpu_limit": 64.0},
        # Privileged port
        {"name": "evil", "image": "registry:5000/evil:1", "port": 22},
        # Bad slug
        {"name": "../host", "image": "registry:5000/evil:1", "port": 3000},
    ],
)
def test_agent_rejects_forbidden_options(bad_payload: dict) -> None:
    agent = _load_agent()
    with pytest.raises(ValidationError):
        agent.DeploySpec(**bad_payload)

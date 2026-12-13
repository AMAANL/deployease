import sys

from app.providers.docker_runtime import (
    DEFAULT_PIDS_LIMIT,
    build_hardened_run_command,
    project_network_name,
)
from app.providers.interfaces import ContainerSpec


def test_l1_hardening_flags_and_traefik_labels() -> None:
    spec = ContainerSpec(
        name="demo-app",
        image="localhost:5001/demo-app:abc123",
        port=3000,
        env={"NODE_ENV": "production"},
        memory_limit_mb=256,
        cpu_limit=0.5,
    )
    cmd = build_hardened_run_command(spec)
    joined = " ".join(cmd)

    assert "--user 10001:10001" in joined
    assert "--read-only" in joined
    assert "--tmpfs /tmp:rw,noexec,nosuid,size=64m" in joined
    assert "--cap-drop ALL" in joined
    assert "--security-opt no-new-privileges:true" in joined
    assert "--memory 256m" in joined
    assert "--memory-swap 256m" in joined
    assert "--cpus 0.5" in joined
    assert f"--pids-limit {DEFAULT_PIDS_LIMIT}" in joined
    assert f"--network {project_network_name('demo-app')}" in joined

    # Must NEVER mount Docker socket or host directories
    assert "docker.sock" not in joined
    assert " -v " not in joined
    assert "--mount" not in joined

    # Traefik routing + health check exclusion marker
    assert "traefik.enable=true" in joined
    assert "Host(`demo-app.localtest.me`)" in joined
    assert "loadbalancer.server.port=3000" in joined
    assert "deployease.healthcheck.count_as_traffic=false" in joined


def test_hostile_fork_bomb_script_exists() -> None:
    assert sys.version_info >= (3, 9)
    from pathlib import Path

    attack = Path(__file__).resolve().parents[2] / "benchmarks" / "hostile" / "fork-bomb-and-oom"
    assert (attack / "Dockerfile").is_file()
    assert (attack / "attack.py").is_file()

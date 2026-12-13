"""Deployment state machine and image builder (Buildpacks + Dockerfile fallback)."""

from __future__ import annotations

import platform
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.config import (
    BUILD_MAX_IMAGE_MB,
    BUILD_MAX_LOG_BYTES,
    BUILD_TIMEOUT_SECONDS,
    LOCAL_REGISTRY,
)

# Valid lifecycle transitions for a deployment.
VALID_TRANSITIONS: dict[str, set[str]] = {
    "queued": {"building", "failed", "stopped"},
    "building": {"built", "failed", "stopped"},
    "built": {"deploying", "failed", "stopped"},
    "deploying": {"running", "failed", "stopped"},
    "running": {"stopped", "failed"},
    "failed": {"queued"},
    "stopped": {"queued", "deploying"},
}


def can_transition(current: str, target: str) -> bool:
    return target in VALID_TRANSITIONS.get(current, set())


def assert_transition(current: str, target: str) -> None:
    if not can_transition(current, target):
        raise ValueError(f"Invalid deployment transition: {current} -> {target}")


class LogCollector:
    """Buffers build log lines up to a hard byte cap and forwards each line to a callback."""

    def __init__(
        self,
        max_bytes: int = BUILD_MAX_LOG_BYTES,
        on_line: Callable[[str], None] | None = None,
    ) -> None:
        self.max_bytes = max_bytes
        self.on_line = on_line
        self._lines: list[str] = []
        self._size = 0
        self.truncated = False

    def append(self, line: str) -> None:
        encoded_len = len(line.encode("utf-8", errors="ignore")) + 1
        if self._size + encoded_len > self.max_bytes:
            if not self.truncated:
                self.truncated = True
                note = f"[deployease] Log truncated at {self.max_bytes // 1024} KB limit."
                self._lines.append(note)
                if self.on_line:
                    self.on_line(note)
            return
        self._lines.append(line)
        self._size += encoded_len
        if self.on_line:
            self.on_line(line)

    def text(self) -> str:
        return "\n".join(self._lines)


@dataclass(frozen=True)
class BuildResult:
    ok: bool
    image_ref: str
    strategy: str  # buildpacks | dockerfile
    logs: str
    error: str | None = None


def choose_build_strategy(repo_dir: Path) -> str:
    """Prefer Cloud Native Buildpacks when available on supported arches, else Dockerfile."""
    has_dockerfile = (repo_dir / "Dockerfile").is_file()
    has_pack = shutil.which("pack") is not None
    arch = platform.machine().lower()
    # Many default CNB builders lag on linux/arm64; fall back to Dockerfile cleanly.
    if has_pack and arch in {"x86_64", "amd64"} and not has_dockerfile:
        return "buildpacks"
    if has_dockerfile:
        return "dockerfile"
    if has_pack:
        return "buildpacks"
    return "dockerfile"


def build_image(
    repo_dir: Path,
    slug: str,
    deployment_id: str,
    *,
    on_line: Callable[[str], None] | None = None,
    timeout_seconds: int = BUILD_TIMEOUT_SECONDS,
    max_image_mb: int = BUILD_MAX_IMAGE_MB,
    push: bool = True,
) -> BuildResult:
    """Build an image from repo_dir and optionally push it to the local registry."""
    collector = LogCollector(on_line=on_line)
    short_id = deployment_id.replace("-", "")[:12]
    image_ref = f"{LOCAL_REGISTRY}/{slug}:{short_id}"
    strategy = choose_build_strategy(repo_dir)

    collector.append(f"[deployease] Build strategy: {strategy} (arch={platform.machine()})")
    if strategy == "buildpacks":
        cmd = [
            "pack",
            "build",
            image_ref,
            "--path",
            str(repo_dir),
            "--builder",
            "paketobuildpacks/builder-jammy-base",
        ]
    else:
        if not (repo_dir / "Dockerfile").is_file():
            collector.append("[deployease] No Dockerfile found and Buildpacks (pack) unavailable.")
            return BuildResult(
                ok=False,
                image_ref=image_ref,
                strategy=strategy,
                logs=collector.text(),
                error="No Dockerfile found and Buildpacks is unavailable on this host.",
            )
        cmd = ["docker", "build", "--pull=false", "-t", image_ref, str(repo_dir)]

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        assert proc.stdout is not None
        for raw in proc.stdout:
            collector.append(raw.rstrip("\n"))
        ret = proc.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        proc.kill()
        msg = f"Build exceeded {timeout_seconds}s time limit."
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, strategy, collector.text(), error=msg)
    except FileNotFoundError as exc:
        msg = f"Build tool not available: {exc.filename}"
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, strategy, collector.text(), error=msg)

    if ret != 0:
        msg = f"Build failed with exit code {ret}."
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, strategy, collector.text(), error=msg)

    size_mb = _inspect_image_size_mb(image_ref)
    if size_mb is not None and size_mb > max_image_mb:
        msg = f"Image size ({size_mb:.1f} MB) exceeds {max_image_mb} MB limit."
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, strategy, collector.text(), error=msg)

    if push and strategy == "dockerfile":
        collector.append(f"[deployease] Pushing {image_ref} to local registry...")
        push_proc = subprocess.run(
            ["docker", "push", image_ref],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if push_proc.returncode != 0:
            err_msg = push_proc.stderr.strip()
            collector.append(f"[deployease] Registry push skipped/failed: {err_msg}")

    collector.append(f"[deployease] Built image {image_ref} successfully.")
    return BuildResult(True, image_ref, strategy, collector.text())


def _inspect_image_size_mb(image_ref: str) -> float | None:
    try:
        proc = subprocess.run(
            ["docker", "image", "inspect", image_ref, "--format", "{{.Size}}"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip().isdigit():
            return int(proc.stdout.strip()) / (1024 * 1024)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None

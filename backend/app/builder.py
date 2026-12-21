"""Deployment state machine and remote BuildKit image builder (no Docker socket in worker)."""

from __future__ import annotations

import platform
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.config import (
    BUILD_MAX_CONTEXT_MB,
    BUILD_MAX_LOG_BYTES,
    BUILD_TIMEOUT_SECONDS,
    BUILDKIT_HOST,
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
    strategy: str  # buildkit | dockerfile
    logs: str
    error: str | None = None


def _dir_size_mb(root: Path) -> float:
    total = 0
    for path in root.rglob("*"):
        if path.is_symlink() or ".git" in path.parts:
            continue
        if path.is_file():
            try:
                total += path.stat().st_size
            except OSError:
                continue
    return total / (1024 * 1024)


def build_image(
    repo_dir: Path,
    slug: str,
    deployment_id: str,
    *,
    dockerfile_dir: Path | None = None,
    on_line: Callable[[str], None] | None = None,
    timeout_seconds: int = BUILD_TIMEOUT_SECONDS,
    max_context_mb: int = BUILD_MAX_CONTEXT_MB,
    push: bool = True,
) -> BuildResult:
    """Send build context to remote rootless BuildKit over build-net and push to registry."""
    collector = LogCollector(on_line=on_line)
    short_id = deployment_id.replace("-", "")[:12]
    image_ref = f"{LOCAL_REGISTRY}/{slug}:{short_id}"
    df_dir = dockerfile_dir or repo_dir

    collector.append(f"[deployease] Build strategy: buildkit (arch={platform.machine()})")

    ctx_mb = _dir_size_mb(repo_dir)
    if ctx_mb > max_context_mb:
        msg = f"Build context ({ctx_mb:.1f} MB) exceeds {max_context_mb} MB limit."
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, "buildkit", collector.text(), error=msg)

    if not (df_dir / "Dockerfile").is_file():
        msg = "No Dockerfile found in build context."
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, "buildkit", collector.text(), error=msg)

    buildctl = shutil.which("buildctl")
    if buildctl is None:
        msg = "Build tool not available: buildctl"
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, "buildkit", collector.text(), error=msg)

    push_flag = "true" if push else "false"
    output_spec = f"type=image,name={image_ref},push={push_flag},registry.insecure=true"
    cmd = [
        buildctl,
        "--addr",
        BUILDKIT_HOST,
        "build",
        "--frontend",
        "dockerfile.v0",
        "--local",
        f"context={repo_dir}",
        "--local",
        f"dockerfile={df_dir}",
        "--output",
        output_spec,
        "--progress=plain",
    ]
    collector.append(f"[deployease] Building {image_ref} via {BUILDKIT_HOST}...")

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
        return BuildResult(False, image_ref, "buildkit", collector.text(), error=msg)
    except OSError as exc:
        msg = f"Builder unreachable: {exc}"
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, "buildkit", collector.text(), error=msg)

    if ret != 0:
        msg = f"Build failed with exit code {ret}."
        collector.append(f"[deployease] ERROR: {msg}")
        return BuildResult(False, image_ref, "buildkit", collector.text(), error=msg)

    collector.append(f"[deployease] Built and pushed {image_ref} successfully.")
    return BuildResult(True, image_ref, "buildkit", collector.text())

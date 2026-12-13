"""Safe shallow git repository fetcher with SSRF, hook, submodule, size, and time limits."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.projects import validate_github_repo_url

DEFAULT_CLONE_TIMEOUT_SECONDS = 60
DEFAULT_MAX_REPO_SIZE_BYTES = 100 * 1024 * 1024  # 100 MB


class FetchError(RuntimeError):
    """Raised when cloning fails or exceeds safety limits."""


def _directory_size_bytes(root: Path) -> int:
    total = 0
    for path in root.rglob("*"):
        if path.is_symlink():
            continue
        if path.is_file():
            try:
                total += path.stat().st_size
            except OSError:
                continue
    return total


@contextmanager
def shallow_clone_repo(
    repo_url: str,
    branch: str = "main",
    *,
    timeout_seconds: int = DEFAULT_CLONE_TIMEOUT_SECONDS,
    max_size_bytes: int = DEFAULT_MAX_REPO_SIZE_BYTES,
) -> Iterator[Path]:
    """Shallow-clone an allowed GitHub repo into a temp dir that is deleted on exit."""
    clean_url = validate_github_repo_url(repo_url)
    tmp_dir = Path(tempfile.mkdtemp(prefix="deployease-clone-"))
    dest = tmp_dir / "repo"

    cmd = [
        "git",
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "core.symlinks=false",
        "-c",
        "protocol.file.allow=never",
        "clone",
        "--depth",
        "1",
        "--single-branch",
        "--branch",
        branch,
        "--no-recurse-submodules",
        "--",
        clean_url,
        str(dest),
    ]
    try:
        subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env={
                "GIT_TERMINAL_PROMPT": "0",
                "PATH": "/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin",
            },
        )
        size = _directory_size_bytes(dest)
        if size > max_size_bytes:
            raise FetchError(
                f"Repository exceeds the {max_size_bytes // (1024 * 1024)} MB size limit."
            )
        yield dest
    except subprocess.TimeoutExpired as exc:
        raise FetchError(f"Cloning timed out after {timeout_seconds} seconds.") from exc
    except subprocess.CalledProcessError as exc:
        msg = (exc.stderr or "Could not clone repository.").strip().splitlines()[-1]
        raise FetchError(f"Git clone failed: {msg}") from exc
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

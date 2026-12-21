"""Strict monorepo root directory validator (no traversal, absolute paths, or symlink escape)."""

from __future__ import annotations

from pathlib import Path, PurePosixPath

MAX_ROOT_DIR_LENGTH = 200


def normalize_root_directory(raw: str | None) -> str:
    """Validate and normalize a project's root_directory setting (default '/')."""
    if raw is None:
        return "/"
    val = raw.strip()
    if not val or val in {"/", "."}:
        return "/"
    if len(val) > MAX_ROOT_DIR_LENGTH:
        raise ValueError("Root directory path is too long (max 200 characters).")
    if "\\" in val or "\x00" in val:
        raise ValueError("Root directory contains invalid characters.")
    if val.startswith("/"):
        raise ValueError("Root directory must be a relative path (do not start with '/').")
    if val.startswith("~"):
        raise ValueError("Root directory must be a relative path inside the repository.")

    parts = PurePosixPath(val).parts
    if any(part == ".." for part in parts):
        raise ValueError("Root directory cannot contain '..' path traversal.")
    cleaned = "/".join(p for p in parts if p not in {"", "."})
    return cleaned or "/"


def resolve_safe_root_dir(repo_dir: Path, root_directory: str) -> Path:
    """Resolve root_directory inside repo_dir, blocking symlink escapes and missing dirs."""
    norm = normalize_root_directory(root_directory)
    repo_resolved = repo_dir.resolve()
    if norm == "/":
        return repo_resolved

    target = repo_resolved / norm
    if not target.exists():
        raise ValueError(f"Root directory '{norm}' was not found inside the repository.")

    target_resolved = target.resolve()
    try:
        target_resolved.relative_to(repo_resolved)
    except ValueError as exc:
        raise ValueError("Root directory escapes the repository via a symlink.") from exc

    if not target_resolved.is_dir():
        raise ValueError(f"Root directory '{norm}' is not a folder.")

    return target_resolved

"""Framework detector: inspects repository files and suggests build/start defaults."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

EXPOSE_RE = re.compile(r"^\s*EXPOSE\s+(\d{2,5})", re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class DetectionResult:
    framework: str
    start_command: str | None
    port: int
    confidence: float
    reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _dockerfile_port(dockerfile: Path, default: int = 8080) -> int:
    match = EXPOSE_RE.search(_read_text(dockerfile))
    if match:
        port = int(match.group(1))
        if 1 <= port <= 65535:
            return port
    return default


def detect_framework(repo_dir: Path) -> DetectionResult:
    """Return {framework, start_command, port, confidence, reasons[]} for a repo folder."""
    reasons: list[str] = []
    pkg_path = repo_dir / "package.json"
    req_path = repo_dir / "requirements.txt"
    dockerfile = repo_dir / "Dockerfile"

    if pkg_path.is_file():
        pkg = _read_json(pkg_path)
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        scripts = pkg.get("scripts", {}) or {}

        if "vite" in deps and "react" in deps:
            reasons.append("Found package.json with react and vite")
            return DetectionResult(
                framework="react-vite",
                start_command=scripts.get("preview") or "nginx -g 'daemon off;'",
                port=8080 if dockerfile.is_file() else 4173,
                confidence=0.95,
                reasons=reasons,
            )

        if "express" in deps:
            reasons.append("Found package.json with express dependency")
            start_cmd = scripts.get("start")
            if start_cmd:
                reasons.append(f"Found start script: {start_cmd}")
                confidence = 0.95
            else:
                reasons.append("Missing scripts.start in package.json")
                confidence = 0.65
            return DetectionResult(
                framework="node-express",
                start_command=start_cmd,
                port=3000,
                confidence=confidence,
                reasons=reasons,
            )

        reasons.append("Found package.json (generic Node.js project)")
        return DetectionResult(
            framework="node",
            start_command=scripts.get("start"),
            port=3000,
            confidence=0.7 if scripts.get("start") else 0.5,
            reasons=reasons,
        )

    if req_path.is_file():
        reqs = _read_text(req_path).lower()
        if "fastapi" in reqs:
            reasons.append("Found fastapi in requirements.txt")
            module = "main:app" if (repo_dir / "main.py").is_file() else "app:app"
            return DetectionResult(
                framework="python-fastapi",
                start_command=f"uvicorn {module} --host 0.0.0.0 --port 8000",
                port=8000,
                confidence=0.95,
                reasons=reasons,
            )
        if "flask" in reqs:
            reasons.append("Found flask in requirements.txt")
            module = "app:app" if (repo_dir / "app.py").is_file() else "main:app"
            return DetectionResult(
                framework="python-flask",
                start_command=f"gunicorn -b 0.0.0.0:5000 {module}",
                port=5000,
                confidence=0.95,
                reasons=reasons,
            )
        reasons.append("Found requirements.txt (generic Python project)")
        return DetectionResult(
            framework="python",
            start_command=None,
            port=8000,
            confidence=0.6,
            reasons=reasons,
        )

    if dockerfile.is_file():
        port = _dockerfile_port(dockerfile)
        reasons.append("Found Dockerfile")
        reasons.append(f"Detected exposed port {port}")
        return DetectionResult(
            framework="dockerfile",
            start_command=None,
            port=port,
            confidence=0.9,
            reasons=reasons,
        )

    return DetectionResult(
        framework="unknown",
        start_command=None,
        port=8080,
        confidence=0.1,
        reasons=["No supported manifest (package.json, requirements.txt, Dockerfile) found"],
    )

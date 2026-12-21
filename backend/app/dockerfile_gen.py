"""Generated Dockerfiles for repositories that do not ship their own (Phase 2).

Templates ALWAYS:
- Use pinned multi-arch base images (linux/arm64 + linux/amd64)
- Run as a non-root user
- Set a sensible HEALTHCHECK
- Never bake env vars or secrets into image layers
- Pass any user start-command override in exec form with zero shell metacharacters
"""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

from app.detector import DetectionResult

FORBIDDEN_SHELL_CHARS_RE = re.compile(r"[;&|`$><\\\n\r]")

DEFAULT_DOCKERIGNORE = """\
.git
.env
.env.*
node_modules
__pycache__
*.pyc
.venv
venv
dist
.DS_Store
"""


def validate_start_command(raw_cmd: str) -> list[str]:
    """Validate an optional start command override and return argv tokens (exec form)."""
    cmd = raw_cmd.strip()
    if not cmd:
        return []
    if len(cmd) > 200:
        raise ValueError("Start command override must be 200 characters or fewer.")
    if FORBIDDEN_SHELL_CHARS_RE.search(cmd):
        raise ValueError(
            "Start command cannot contain shell operators (;, &, |, `, $, >, <, or backslashes)."
        )
    try:
        tokens = shlex.split(cmd)
    except ValueError as exc:
        raise ValueError(f"Could not parse start command: {exc}") from exc
    if not tokens:
        return []
    return tokens


def _detect_node_pm(repo_dir: Path) -> tuple[str, str]:
    if (repo_dir / "pnpm-lock.yaml").is_file():
        return "pnpm", "corepack enable && pnpm install --frozen-lockfile"
    if (repo_dir / "yarn.lock").is_file():
        return "yarn", "corepack enable && yarn install --frozen-lockfile"
    if (repo_dir / "package-lock.json").is_file():
        return "npm", "npm ci --omit=dev"
    return "npm", "npm install --omit=dev"


def _detect_node_major(repo_dir: Path) -> int:
    pkg_path = repo_dir / "package.json"
    if pkg_path.is_file():
        try:
            data = json.loads(pkg_path.read_text(encoding="utf-8"))
            node_spec = str(data.get("engines", {}).get("node", ""))
            match = re.search(r"(\d{2})", node_spec)
            if match:
                major = int(match.group(1))
                if major in {18, 20, 22}:
                    return major
        except (OSError, json.JSONDecodeError):
            pass
    return 22


def generate_dockerfile(
    repo_dir: Path,
    detection: DetectionResult,
    *,
    start_command_override: str | None = None,
) -> tuple[str, str]:
    """Return (dockerfile_contents, one_line_explanation) or raise ValueError if low confidence."""
    override_argv = (
        validate_start_command(start_command_override) if start_command_override else []
    )

    if detection.confidence < 0.5 and not override_argv:
        raise ValueError(
            "We could not tell what kind of app this is. "
            "Add a Dockerfile or tell us the start command."
        )

    fw = detection.framework
    port = detection.port

    if fw in {"node-express", "node"}:
        major = _detect_node_major(repo_dir)
        pm, install_cmd = _detect_node_pm(repo_dir)
        cmd_json = json.dumps(override_argv if override_argv else [pm, "start"])
        explanation = f"Generated a Node {major} container using {pm} (runs as non-root user)."
        hc = (
            f"HEALTHCHECK --interval=15s --timeout=3s --retries=3 "
            f"CMD wget -qO- http://127.0.0.1:{port}/health >/dev/null 2>&1 || exit 1"
        )
        df = f"""\
FROM node:{major}-alpine
WORKDIR /app
COPY package*.json yarn.lock* pnpm-lock.yaml* ./
RUN {install_cmd}
COPY . .
RUN adduser -D -u 10001 appuser && chown -R appuser:appuser /app
USER appuser
ENV PORT={port}
EXPOSE {port}
{hc}
CMD {cmd_json}
"""
        return df, explanation

    if fw == "react-vite":
        major = _detect_node_major(repo_dir)
        explanation = (
            f"Generated a 2-stage React/Vite build (Node {major} builder -> unprivileged nginx)."
        )
        hc = (
            "HEALTHCHECK --interval=15s --timeout=3s --retries=3 "
            "CMD wget -qO- http://127.0.0.1:8080/ >/dev/null 2>&1 || exit 1"
        )
        df = f"""\
FROM node:{major}-alpine AS build
WORKDIR /app
COPY package*.json yarn.lock* pnpm-lock.yaml* ./
RUN npm install
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
{hc}
CMD ["nginx", "-g", "daemon off;"]
"""
        return df, explanation

    if fw in {"python-fastapi", "python-flask", "python"}:
        if override_argv:
            cmd_list = override_argv
        elif fw == "python-fastapi":
            module = "main:app" if (repo_dir / "main.py").is_file() else "app:app"
            cmd_list = ["uvicorn", module, "--host", "0.0.0.0", "--port", str(port)]
        elif fw == "python-flask":
            module = "app:app" if (repo_dir / "app.py").is_file() else "main:app"
            cmd_list = ["gunicorn", "-b", f"0.0.0.0:{port}", module]
        else:
            raise ValueError(
                "We could not tell how to start this Python app. "
                "Add a Dockerfile or tell us the start command."
            )
        cmd_json = json.dumps(cmd_list)
        explanation = f"Generated a Python 3.12-slim venv container for {fw} (non-root user)."
        hc = (
            "HEALTHCHECK --interval=15s --timeout=3s --retries=3 "
            f'CMD python -c "import urllib.request; '
            f"urllib.request.urlopen('http://127.0.0.1:{port}/health')\" || exit 1"
        )
        df = f"""\
FROM python:3.12-slim
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN adduser --disabled-password --gecos "" --uid 10001 appuser && chown -R appuser:appuser /app
USER appuser
ENV PORT={port}
EXPOSE {port}
{hc}
CMD {cmd_json}
"""
        return df, explanation

    if fw == "static-html":
        explanation = "Generated a lightweight unprivileged nginx container for static HTML."
        hc = (
            "HEALTHCHECK --interval=15s --timeout=3s --retries=3 "
            "CMD wget -qO- http://127.0.0.1:8080/ >/dev/null 2>&1 || exit 1"
        )
        df = f"""\
FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY . /usr/share/nginx/html
EXPOSE 8080
{hc}
CMD ["nginx", "-g", "daemon off;"]
"""
        return df, explanation

    raise ValueError(
        "We could not tell what kind of app this is. "
        "Add a Dockerfile or tell us the start command."
    )

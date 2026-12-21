"""Background build & deploy worker: BuildKit over build-net + runtime-agent over runtime-net."""

from __future__ import annotations

import json
import shutil
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

import redis

from app.builder import assert_transition, build_image
from app.config import BUILD_QUEUE_KEY, LOG_CHANNEL_PREFIX, REDIS_URL
from app.db import SessionLocal
from app.detector import detect_framework
from app.dockerfile_gen import DEFAULT_DOCKERIGNORE, generate_dockerfile
from app.env_vars import load_project_env_map, load_project_secret_values
from app.fetcher import shallow_clone_repo
from app.models import Deployment, Project
from app.providers.agent_runtime import RuntimeAgentClient
from app.providers.interfaces import ContainerSpec
from app.root_dir import resolve_safe_root_dir
from app.secret_scan import scan_repo_for_secrets
from app.secrets_vault import redact_secrets


def _publish(client: redis.Redis, deployment_id: str, line: str) -> None:
    try:
        client.publish(f"{LOG_CHANNEL_PREFIX}{deployment_id}", line)
    except redis.RedisError:
        pass


def process_deployment(deployment_id: str, redis_client: redis.Redis | None = None) -> None:
    client = redis_client or redis.from_url(REDIS_URL, decode_responses=True)
    agent = RuntimeAgentClient()

    with SessionLocal() as db:
        deployment = db.get(Deployment, deployment_id)
        if deployment is None:
            return
        project = db.get(Project, deployment.project_id)
        if project is None:
            return

        project_env = load_project_env_map(db, project.id)
        project_secrets = load_project_secret_values(db, project.id)
        log_buf: list[str] = []

        def emit(line: str) -> None:
            safe = redact_secrets(line, project_secrets)
            log_buf.append(safe)
            _publish(client, deployment.id, safe)

        started_at = time.monotonic()
        gen_dir: Path | None = None
        try:
            assert_transition(deployment.status, "building")
            deployment.status = "building"
            deployment.updated_at = datetime.now(UTC)
            db.commit()

            emit(f"[deployease] Cloning {project.repo_url} ({project.branch})...")
            with shallow_clone_repo(project.repo_url, project.branch) as repo_dir:
                app_dir = resolve_safe_root_dir(repo_dir, project.root_directory)
                if project.root_directory not in {"", "/"}:
                    emit(f"[deployease] Using root directory: {project.root_directory}")

                detection = detect_framework(app_dir)
                deployment.framework = detection.framework
                deployment.port = detection.port
                emit(
                    f"[deployease] Detected {detection.framework} "
                    f"(port {detection.port}, confidence {detection.confidence:.0%})"
                )

                scan = scan_repo_for_secrets(app_dir)
                deployment.secret_findings_count = scan.findings_count
                emit(f"[deployease] Secret scan: {scan.message}")

                dockerfile_dir: Path | None = None
                if not (app_dir / "Dockerfile").is_file():
                    gen_df, explanation = generate_dockerfile(
                        app_dir,
                        detection,
                        start_command_override=project.start_command_override,
                    )
                    gen_dir = Path(tempfile.mkdtemp(prefix="deployease-df-"))
                    (gen_dir / "Dockerfile").write_text(gen_df, encoding="utf-8")
                    if not (app_dir / ".dockerignore").is_file():
                        (app_dir / ".dockerignore").write_text(
                            DEFAULT_DOCKERIGNORE, encoding="utf-8"
                        )
                    dockerfile_dir = gen_dir
                    emit(f"[deployease] {explanation}")
                    emit("[deployease] Generated Dockerfile:")
                    for line in gen_df.splitlines():
                        emit(f"  {line}")

                result = build_image(
                    app_dir,
                    project.slug,
                    deployment.id,
                    dockerfile_dir=dockerfile_dir,
                    on_line=emit,
                )
                deployment.build_logs = redact_secrets("\n".join(log_buf), project_secrets)
                deployment.duration_seconds = int(time.monotonic() - started_at)
                deployment.image_ref = result.image_ref

                if not result.ok:
                    assert_transition(deployment.status, "failed")
                    deployment.status = "failed"
                    deployment.error_message = result.error
                    project.status = "failed"
                    deployment.updated_at = datetime.now(UTC)
                    db.commit()
                    return

                assert_transition(deployment.status, "built")
                deployment.status = "built"
                deployment.updated_at = datetime.now(UTC)
                db.commit()

                # Deploy built image via narrow runtime-agent (worker has no docker.sock)
                assert_transition(deployment.status, "deploying")
                deployment.status = "deploying"
                project.status = "deploying"
                db.commit()
                emit("[deployease] Starting hardened container via runtime-agent...")

                run_status = agent.deploy(
                    ContainerSpec(
                        name=project.slug,
                        image=result.image_ref,
                        port=deployment.port,
                        env=project_env,
                    )
                )
                if run_status.state == "awake":
                    assert_transition(deployment.status, "running")
                    deployment.status = "running"
                    deployment.container_id = run_status.message or f"de-app-{project.slug}"
                    deployment.live_url = run_status.endpoint
                    project.status = "running"
                    emit(f"[deployease] App is live at {run_status.endpoint}")
                else:
                    assert_transition(deployment.status, "failed")
                    deployment.status = "failed"
                    deployment.error_message = run_status.message
                    project.status = "failed"
                    emit(f"[deployease] ERROR: {run_status.message}")

                deployment.build_logs = redact_secrets("\n".join(log_buf), project_secrets)
                deployment.duration_seconds = int(time.monotonic() - started_at)
                deployment.updated_at = datetime.now(UTC)
                db.commit()
        except Exception as exc:
            emit(f"[deployease] ERROR: {exc}")
            deployment.status = "failed"
            deployment.error_message = str(exc)
            deployment.build_logs = redact_secrets("\n".join(log_buf), project_secrets)
            deployment.duration_seconds = int(time.monotonic() - started_at)
            deployment.updated_at = datetime.now(UTC)
            project.status = "failed"
            db.commit()
        finally:
            if gen_dir is not None:
                shutil.rmtree(gen_dir, ignore_errors=True)
            _publish(client, deployment.id, "[deployease] __EOF__")


def run_worker_forever() -> None:
    client = redis.from_url(REDIS_URL, decode_responses=True)
    print(f"DeployEase worker listening on {BUILD_QUEUE_KEY}...")
    while True:
        try:
            item = client.blpop(BUILD_QUEUE_KEY, timeout=5)
            if item is None:
                continue
            _, raw_payload = item
            payload = json.loads(raw_payload)
            dep_id = payload.get("deployment_id")
            if dep_id:
                process_deployment(dep_id, redis_client=client)
        except redis.RedisError as exc:
            print(f"Redis error: {exc}")
            time.sleep(2)


if __name__ == "__main__":
    run_worker_forever()

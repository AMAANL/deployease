"""Background build worker consuming jobs from Redis and streaming logs via pub/sub."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime

import redis

from app.builder import assert_transition, build_image
from app.config import BUILD_QUEUE_KEY, LOG_CHANNEL_PREFIX, REDIS_URL
from app.db import SessionLocal
from app.detector import detect_framework
from app.env_vars import load_project_secret_values
from app.fetcher import shallow_clone_repo
from app.models import Deployment, Project
from app.secret_scan import scan_repo_for_secrets
from app.secrets_vault import redact_secrets


def _publish(client: redis.Redis, deployment_id: str, line: str) -> None:
    try:
        client.publish(f"{LOG_CHANNEL_PREFIX}{deployment_id}", line)
    except redis.RedisError:
        pass


def process_deployment(deployment_id: str, redis_client: redis.Redis | None = None) -> None:
    client = redis_client or redis.from_url(REDIS_URL, decode_responses=True)
    with SessionLocal() as db:
        deployment = db.get(Deployment, deployment_id)
        if deployment is None:
            return
        project = db.get(Project, deployment.project_id)
        if project is None:
            return

        project_secrets = load_project_secret_values(db, project.id)

        def emit(line: str) -> None:
            _publish(client, deployment.id, redact_secrets(line, project_secrets))

        started_at = time.monotonic()
        try:
            assert_transition(deployment.status, "building")
            deployment.status = "building"
            deployment.updated_at = datetime.now(UTC)
            db.commit()

            emit(f"[deployease] Cloning {project.repo_url} ({project.branch})...")
            with shallow_clone_repo(project.repo_url, project.branch) as repo_dir:
                detection = detect_framework(repo_dir)
                deployment.framework = detection.framework
                deployment.port = detection.port
                emit(
                    f"[deployease] Detected {detection.framework} "
                    f"(port {detection.port}, confidence {detection.confidence:.0%})"
                )

                scan = scan_repo_for_secrets(repo_dir)
                deployment.secret_findings_count = scan.findings_count
                emit(f"[deployease] Secret scan: {scan.message}")

                result = build_image(repo_dir, project.slug, deployment.id, on_line=emit)
                deployment.build_logs = redact_secrets(result.logs, project_secrets)
                deployment.duration_seconds = int(time.monotonic() - started_at)
                deployment.image_ref = result.image_ref
                if result.ok:
                    assert_transition(deployment.status, "built")
                    deployment.status = "built"
                    project.status = "built"
                else:
                    assert_transition(deployment.status, "failed")
                    deployment.status = "failed"
                    deployment.error_message = result.error
                    project.status = "failed"
                deployment.updated_at = datetime.now(UTC)
                db.commit()
        except Exception as exc:
            deployment.status = "failed"
            deployment.error_message = str(exc)
            deployment.build_logs = (deployment.build_logs + f"\n[deployease] ERROR: {exc}").strip()
            deployment.updated_at = datetime.now(UTC)
            project.status = "failed"
            db.commit()
            emit(f"[deployease] ERROR: {exc}")
        finally:
            emit("[deployease] __EOF__")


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

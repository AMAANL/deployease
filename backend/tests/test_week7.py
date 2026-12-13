from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Deployment
from app.providers.docker_runtime import next_crash_restart_delay
from app.secrets_vault import (
    MASKED_VALUE,
    REDACTED_MARKER,
    decrypt_secret,
    encrypt_secret,
    redact_secrets,
)


def _auth_header(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/api/auth/signup", json={"email": email, "password": "StrongPass123!"})
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_fernet_roundtrip_and_redaction() -> None:
    secret = "super-sensitive-value-98765"
    token = encrypt_secret(secret)
    assert token != secret
    assert decrypt_secret(token) == secret

    log_line = f"Connecting with API_KEY={secret} succeeded"
    cleaned = redact_secrets(log_line, [secret])
    assert secret not in cleaned
    assert REDACTED_MARKER in cleaned


def test_env_vars_are_masked_in_api_responses(client: TestClient) -> None:
    headers = _auth_header(client, "vault@example.com")
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Vault App", "repo_url": "https://github.com/AMAANL/deployease"},
    ).json()

    secret_val = "only-stored-encrypted-12345"
    saved = client.put(
        f"/api/projects/{proj['id']}/env-vars",
        headers=headers,
        json={"key": "api_key", "value": secret_val},
    )
    assert saved.status_code == 200
    assert saved.json()["key"] == "API_KEY"
    assert saved.json()["value"] == MASKED_VALUE
    assert secret_val not in saved.text

    listed = client.get(f"/api/projects/{proj['id']}/env-vars", headers=headers)
    assert listed.status_code == 200
    assert secret_val not in listed.text


def test_rollback_restores_previous_successful_image(
    client: TestClient, db_session: Session
) -> None:
    headers = _auth_header(client, "rollback@example.com")
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Rollback App", "repo_url": "https://github.com/AMAANL/deployease"},
    ).json()

    prev = Deployment(
        project_id=proj["id"],
        status="stopped",
        framework="python-fastapi",
        port=8000,
        image_ref="localhost:5001/rollback-app:v1",
        commit_sha="a1b2c3d",
    )
    db_session.add(prev)
    db_session.commit()
    db_session.refresh(prev)

    rolled = client.post(f"/api/deployments/{prev.id}/rollback", headers=headers)
    assert rolled.status_code == 200
    assert rolled.json()["image_ref"] == "localhost:5001/rollback-app:v1"
    assert rolled.json()["status"] == "running"


def test_crash_loop_backoff_marks_unhealthy() -> None:
    assert next_crash_restart_delay(0) == 2
    assert next_crash_restart_delay(1) == 5
    assert next_crash_restart_delay(2) == 15
    assert next_crash_restart_delay(3) is None

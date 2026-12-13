from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import MAX_FAILED_LOGINS, RATE_LIMIT_MAX_REQUESTS
from app.models import AuditEvent, User


def _signup(client: TestClient, email: str, password: str = "StrongPass123!") -> dict:
    res = client.post("/api/auth/signup", json={"email": email, "password": password})
    assert res.status_code == 201, res.text
    return res.json()


def test_auth_happy_path(client: TestClient, db_session: Session) -> None:
    signup_data = _signup(client, "alice@example.com")
    token = signup_data["access_token"]
    assert signup_data["user"]["role"] == "user"

    # Protected route works with valid token
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Refresh works via HttpOnly cookie
    refreshed = client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    new_token = refreshed.json()["access_token"]

    # Logout revokes tokens
    out = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {new_token}"})
    assert out.status_code == 200

    # Old token is now rejected
    after_logout = client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"})
    assert after_logout.status_code == 401

    # Login again works
    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
    )
    assert login.status_code == 200

    events = db_session.scalars(select(AuditEvent.event_type)).all()
    assert "signup" in events
    assert "logout" in events
    assert "login_success" in events


def test_wrong_password_and_account_lockout(client: TestClient, db_session: Session) -> None:
    _signup(client, "bob@example.com", "CorrectHorse1!")

    for _ in range(MAX_FAILED_LOGINS):
        res = client.post(
            "/api/auth/login",
            json={"email": "bob@example.com", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    locked = client.post(
        "/api/auth/login",
        json={"email": "bob@example.com", "password": "CorrectHorse1!"},
    )
    assert locked.status_code == 423

    events = db_session.scalars(select(AuditEvent.event_type)).all()
    assert "login_failed" in events
    assert "account_locked" in events


def test_rate_limiting_on_login(client: TestClient) -> None:
    statuses = []
    for _ in range(RATE_LIMIT_MAX_REQUESTS + 2):
        res = client.post(
            "/api/auth/login",
            json={"email": "limit@example.com", "password": "WrongPassword!"},
        )
        statuses.append(res.status_code)
    assert 429 in statuses


def test_role_check_and_role_change_audit(client: TestClient, db_session: Session) -> None:
    alice = _signup(client, "user@example.com")
    bob = _signup(client, "admin@example.com")

    # Regular user cannot view admin audit log
    forbidden = client.get(
        "/api/admin/audit-events",
        headers={"Authorization": f"Bearer {alice['access_token']}"},
    )
    assert forbidden.status_code == 403

    # Promote bob to admin directly in DB for test setup
    bob_row = db_session.get(User, bob["user"]["id"])
    assert bob_row is not None
    bob_row.role = "admin"
    db_session.commit()

    # Admin can change alice's role and view audit events
    promoted = client.patch(
        f"/api/admin/users/{alice['user']['id']}/role",
        json={"role": "admin"},
        headers={"Authorization": f"Bearer {bob['access_token']}"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"

    audit_res = client.get(
        "/api/admin/audit-events",
        headers={"Authorization": f"Bearer {bob['access_token']}"},
    )
    assert audit_res.status_code == 200
    assert any(e["event_type"] == "role_change" for e in audit_res.json())


def test_sql_injection_attempt_on_login_is_rejected(client: TestClient) -> None:
    _signup(client, "victim@example.com", "SafePass123!")

    res = client.post(
        "/api/auth/login",
        json={"email": "' OR '1'='1' --", "password": "' OR '1'='1"},
    )
    # Rejected by Pydantic email validation (422) — never executed as SQL.
    assert res.status_code in (401, 422)

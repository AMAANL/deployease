from fastapi.testclient import TestClient

from app.builder import LogCollector, assert_transition, can_transition


def _signup_header(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/api/auth/signup", json={"email": email, "password": "StrongPass123!"})
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_deployment_state_machine() -> None:
    assert can_transition("queued", "building")
    assert can_transition("building", "built")
    assert can_transition("building", "failed")
    assert can_transition("built", "deploying")
    assert can_transition("deploying", "running")
    assert can_transition("running", "stopped")
    assert not can_transition("queued", "running")
    try:
        assert_transition("queued", "running")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for invalid transition")


def test_log_collector_caps_size() -> None:
    seen: list[str] = []
    collector = LogCollector(max_bytes=40, on_line=seen.append)
    collector.append("first line of logs")
    collector.append("second line that pushes over the cap")
    assert collector.truncated is True
    assert "Log truncated" in collector.text()
    assert seen[-1].startswith("[deployease] Log truncated")


def test_trigger_and_list_deployments(client: TestClient) -> None:
    headers = _signup_header(client, "deploy@example.com")
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Sample API", "repo_url": "https://github.com/AMAANL/deployease"},
    ).json()

    created = client.post(f"/api/projects/{proj['id']}/deployments", headers=headers)
    assert created.status_code == 201
    dep = created.json()
    assert dep["status"] == "queued"

    listed = client.get(f"/api/projects/{proj['id']}/deployments", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = client.get(f"/api/deployments/{dep['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == dep["id"]

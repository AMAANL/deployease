import pytest
from fastapi.testclient import TestClient


def _auth_header(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/signup",
        json={"email": email, "password": "StrongPass123!"},
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_projects_crud_and_defaults(client: TestClient) -> None:
    headers = _auth_header(client, "owner@example.com")

    created = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "My First App", "repo_url": "https://github.com/AMAANL/deployease.git"},
    )
    assert created.status_code == 201, created.text
    project = created.json()
    assert project["slug"] == "my-first-app"
    assert project["repo_url"] == "https://github.com/AMAANL/deployease"
    assert project["sleep_policy"] == "smart"
    assert project["isolation_level"] == "strongest-available"

    listed = client.get("/api/projects", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = client.get(f"/api/projects/{project['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == project["id"]

    deleted = client.delete(f"/api/projects/{project['id']}", headers=headers)
    assert deleted.status_code == 200

    assert client.get(f"/api/projects/{project['id']}", headers=headers).status_code == 404


def test_project_owner_isolation(client: TestClient) -> None:
    alice = _auth_header(client, "alice@example.com")
    bob = _auth_header(client, "bob@example.com")

    created = client.post(
        "/api/projects",
        headers=alice,
        json={"name": "Alice App", "repo_url": "https://github.com/AMAANL/deployease"},
    )
    pid = created.json()["id"]

    assert client.get(f"/api/projects/{pid}", headers=bob).status_code == 404
    assert client.delete(f"/api/projects/{pid}", headers=bob).status_code == 404


def test_project_quota_limit(client: TestClient) -> None:
    headers = _auth_header(client, "quota@example.com")

    for idx in range(3):
        res = client.post(
            "/api/projects",
            headers=headers,
            json={"name": f"App {idx}", "repo_url": "https://github.com/AMAANL/deployease"},
        )
        assert res.status_code == 201

    fourth = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "App 4", "repo_url": "https://github.com/AMAANL/deployease"},
    )
    assert fourth.status_code == 403
    assert "free limit of 3 projects" in fourth.json()["detail"]

    quota = client.get("/api/projects/quota", headers=headers)
    assert quota.status_code == 200
    assert quota.json() == {"used": 3, "max_projects": 3}


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "http://github.com/AMAANL/deployease",
        "ftp://github.com/AMAANL/deployease",
        "https://localhost/owner/repo",
        "https://127.0.0.1/owner/repo",
        "https://169.254.169.254/latest/meta-data/",
        "https://internal.local/owner/repo",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://evil.com/owner/repo",
        "https://user:pass@github.com/owner/repo",
        "https://github.com/only-owner",
        "https://github.com/owner/repo?token=abc",
    ],
)
def test_rejects_invalid_and_ssrf_repo_urls(client: TestClient, bad_url: str) -> None:
    headers = _auth_header(client, "sec@example.com")
    res = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Bad App", "repo_url": bad_url},
    )
    assert res.status_code == 400, f"Expected 400 for {bad_url}, got {res.status_code}"

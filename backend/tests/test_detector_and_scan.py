import shutil
from pathlib import Path

import pytest

from app.detector import detect_framework
from app.fetcher import shallow_clone_repo
from app.secret_scan import scan_repo_for_secrets

SAMPLES = Path(__file__).resolve().parents[2] / "sample-apps"


@pytest.mark.parametrize(
    ("subdir", "expected_framework", "expected_port"),
    [
        ("node-express", "node-express", 3000),
        ("react-vite", "react-vite", 8080),
        ("python-flask", "python-flask", 5000),
        ("python-fastapi", "python-fastapi", 8000),
        ("custom-dockerfile", "dockerfile", 8080),
    ],
)
def test_detects_all_sample_apps(
    subdir: str, expected_framework: str, expected_port: int
) -> None:
    result = detect_framework(SAMPLES / subdir)
    assert result.framework == expected_framework
    assert result.port == expected_port
    assert result.confidence >= 0.85
    assert result.reasons


@pytest.mark.parametrize(
    ("subdir", "expected_framework"),
    [
        ("broken/missing-start-script", "node-express"),
        ("broken/wrong-port", "node-express"),
        ("broken/missing-dependency", "python-flask"),
        ("broken/bad-node-version", "node-express"),
        ("broken/out-of-memory", "python-flask"),
    ],
)
def test_detects_broken_apps(subdir: str, expected_framework: str) -> None:
    result = detect_framework(SAMPLES / subdir)
    assert result.framework == expected_framework
    if subdir == "broken/missing-start-script":
        assert result.start_command is None
        assert any("Missing scripts.start" in r for r in result.reasons)


def test_fetcher_rejects_disallowed_urls() -> None:
    for bad in ("file:///etc/passwd", "http://github.com/a/b", "https://127.0.0.1/a/b"):
        with pytest.raises(ValueError), shallow_clone_repo(bad):
            pass


def test_gitleaks_flags_planted_fake_secret_without_storing_value(tmp_path: Path) -> None:
    if shutil.which("gitleaks") is None:
        pytest.skip("gitleaks binary not installed in this environment")

    # Assemble fake key dynamically so git history itself never contains a literal token.
    fake_secret = "".join(["ghp_", "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"])
    (tmp_path / "config.env").write_text(f"TOKEN={fake_secret}\n", encoding="utf-8")

    result = scan_repo_for_secrets(tmp_path)
    assert result.status == "findings"
    assert result.findings_count >= 1
    assert fake_secret not in result.message
    assert fake_secret not in str(result.to_dict())

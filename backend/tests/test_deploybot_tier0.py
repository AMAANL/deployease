from app.deploybot import diagnose_logs, load_catalogue


def test_catalogue_has_at_least_25_rules() -> None:
    rules = load_catalogue()
    assert len(rules) >= 25


def test_diagnose_returns_evidence_line_numbers() -> None:
    log = (
        "Step 1/5: Installing packages...\n"
        "Collecting flask\n"
        "ModuleNotFoundError: No module named 'requests'\n"
    )
    matches = diagnose_logs(log)
    assert matches
    top = matches[0]
    assert top.id == "python-module-not-found"
    assert top.evidence_line_numbers == [3]
    assert "requests" in top.evidence_lines[0]


def test_diagnose_docker_tool_missing_real_error() -> None:
    log = (
        "[deployease] Build strategy: dockerfile (arch=aarch64)\n"
        "[deployease] ERROR: Build tool not available: docker\n"
    )
    matches = diagnose_logs(log)
    assert any(m.id == "docker-tool-missing" for m in matches)

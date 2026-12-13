"""Repository secret scan using gitleaks (stores counts & rule IDs only, never secrets)."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SecretScanResult:
    status: str  # clean | findings | unavailable | error
    findings_count: int
    rule_ids: list[str]
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def scan_repo_for_secrets(repo_dir: Path, *, timeout_seconds: int = 60) -> SecretScanResult:
    """Run gitleaks on a local repo directory without persisting any matched secret text."""
    binary = shutil.which("gitleaks")
    if binary is None:
        return SecretScanResult(
            status="unavailable",
            findings_count=0,
            rule_ids=[],
            message="gitleaks is not installed in this environment.",
        )

    cmd = [
        binary,
        "detect",
        "--source",
        str(repo_dir),
        "--no-git",
        "--redact",
        "--report-format",
        "json",
        "--report-path",
        "-",
        "--exit-code",
        "1",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return SecretScanResult(
            status="error",
            findings_count=0,
            rule_ids=[],
            message="Secret scan timed out.",
        )

    if proc.returncode == 0:
        return SecretScanResult(
            status="clean",
            findings_count=0,
            rule_ids=[],
            message="No leaked secrets detected.",
        )

    if proc.returncode == 1:
        try:
            items = json.loads(proc.stdout or "[]")
        except json.JSONDecodeError:
            items = []
        rule_ids = sorted(
            {str(item.get("RuleID", "unknown")) for item in items if isinstance(item, dict)}
        )
        count = len(items) if isinstance(items, list) and items else 1
        return SecretScanResult(
            status="findings",
            findings_count=count,
            rule_ids=rule_ids,
            message=f"Found {count} potential leaked secret(s). Secret values were NOT stored.",
        )

    return SecretScanResult(
        status="error",
        findings_count=0,
        rule_ids=[],
        message="Secret scan failed to run.",
    )

"""DeployBot Tier 0: deterministic rule-based log matcher with evidence line numbers."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

CATALOGUE_PATH = Path(__file__).resolve().parent / "catalogue.yaml"
SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    pattern: str
    plain_explanation: str
    fix_steps: list[str]
    severity: str
    compiled: re.Pattern[str]


@dataclass(frozen=True)
class DiagnosisMatch:
    id: str
    title: str
    plain_explanation: str
    fix_steps: list[str]
    severity: str
    evidence_line_numbers: list[int]
    evidence_lines: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@lru_cache(maxsize=1)
def load_catalogue(path: Path = CATALOGUE_PATH) -> tuple[Rule, ...]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    rules: list[Rule] = []
    for item in raw.get("rules", []):
        rules.append(
            Rule(
                id=str(item["id"]),
                title=str(item["title"]),
                pattern=str(item["pattern"]),
                plain_explanation=str(item["plain_explanation"]),
                fix_steps=[str(s) for s in item.get("fix_steps", [])],
                severity=str(item.get("severity", "medium")),
                compiled=re.compile(str(item["pattern"]), re.IGNORECASE),
            )
        )
    return tuple(rules)


def diagnose_logs(log_text: str, *, max_evidence_per_rule: int = 3) -> list[DiagnosisMatch]:
    """Scan log text line-by-line and return matching Tier 0 rules with 1-based line numbers."""
    lines = log_text.splitlines()
    if not lines:
        return []

    matches: list[DiagnosisMatch] = []
    for rule in load_catalogue():
        line_nums: list[int] = []
        snippets: list[str] = []
        for idx, line in enumerate(lines, start=1):
            if rule.compiled.search(line):
                line_nums.append(idx)
                snippets.append(line.strip()[:240])
                if len(line_nums) >= max_evidence_per_rule:
                    break
        if line_nums:
            matches.append(
                DiagnosisMatch(
                    id=rule.id,
                    title=rule.title,
                    plain_explanation=rule.plain_explanation,
                    fix_steps=rule.fix_steps,
                    severity=rule.severity,
                    evidence_line_numbers=line_nums,
                    evidence_lines=snippets,
                )
            )

    matches.sort(key=lambda m: SEVERITY_RANK.get(m.severity, 0), reverse=True)
    return matches

"""Failure corpus v1 builder and DeployBot Tier 0 evaluator.

Writes 20 sanitized failure logs (5 broken sample apps + 15 common beginner failures)
and labels.csv into benchmarks/deploy-success/corpus/, then measures coverage and accuracy.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
CORPUS_DIR = ROOT / "benchmarks" / "deploy-success" / "corpus"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.deploybot import diagnose_logs  # noqa: E402

CORPUS_CASES: list[tuple[str, str, str, str]] = [
    # (filename, true_rule_id, source, log_text)
    ("01_missing_start_script.log", "missing-start-script", "sample-app",
     "npm error Missing script: \"start\"\nnpm error To see a list of scripts, run: npm run"),
    ("02_wrong_port.log", "wrong-port-binding", "sample-app",
     "Express sample starting...\nListening on 127.0.0.1:9999\nTraefik error: bad gateway"),
    ("03_missing_dependency.log", "python-module-not-found", "sample-app",
     "Traceback (most recent call last):\n  File \"app.py\", line 1\nModuleNotFoundError: No module named 'requests'"),
    ("04_bad_node_version.log", "bad-node-version", "sample-app",
     "npm WARN EBADENGINE Unsupported engine {\nnpm WARN EBADENGINE   required: { node: '12.x' }\n}"),
    ("05_out_of_memory.log", "out-of-memory", "sample-app",
     "Allocating 256MB...\nContainer stopped with exit code 137\nReason: OOMKilled"),
    ("06_node_module_missing.log", "node-module-not-found", "synthetic-public",
     "Error: Cannot find module 'dotenv'\nRequire stack: /app/server.js"),
    ("07_port_in_use.log", "port-already-in-use", "synthetic-public",
     "Error: listen EADDRINUSE: address already in use :::3000"),
    ("08_missing_env_var.log", "missing-env-var", "synthetic-public",
     "Traceback:\n  File \"settings.py\", line 4\nKeyError: 'DATABASE_URL'"),
    ("09_lockfile_mismatch.log", "npm-lockfile-mismatch", "synthetic-public",
     "npm error code EUSAGE\nnpm error `npm ci` can only install when your package.json and package-lock.json are in sync"),
    ("10_pip_conflict.log", "pip-dependency-conflict", "synthetic-public",
     "ERROR: ResolutionImpossible: for help visit https://pip.pypa.io/"),
    ("11_build_timeout.log", "build-timeout", "synthetic-public",
     "[deployease] ERROR: Build exceeded 300s time limit."),
    ("12_permission_denied.log", "permission-denied", "synthetic-public",
     "PermissionError: [Errno 13] Permission denied: '/app/cache.db'"),
    ("13_read_only_fs.log", "read-only-filesystem", "synthetic-public",
     "OSError: [Errno 30] Read-only file system: '/app/data.sqlite'"),
    ("14_db_refused.log", "db-connection-refused", "synthetic-public",
     "sqlalchemy.exc.OperationalError: (psycopg.OperationalError) could not connect to server: Connection refused"),
    ("15_dns_failed.log", "dns-resolution-failed", "synthetic-public",
     "socket.gaierror: [Errno -2] Name or service not known"),
    ("16_python_syntax.log", "syntax-error-python", "synthetic-public",
     "  File \"main.py\", line 12\n    return jsonify(ok=True\n                          ^\nSyntaxError: '(' was never closed"),
    ("17_docker_base_missing.log", "docker-base-image-not-found", "synthetic-public",
     "ERROR: failed to solve: python:9.99-slim: manifest unknown"),
    ("18_copy_missing.log", "copy-file-not-found", "synthetic-public",
     "ERROR: failed to solve: failed to compute cache key: failed to calculate checksum of ref: \"/config.yaml\": not found"),
    ("19_git_clone_failed.log", "git-clone-failed", "synthetic-public",
     "[deployease] ERROR: Git clone failed: fatal: Remote branch dev not found in upstream origin"),
    ("20_docker_tool_missing.log", "docker-tool-missing", "real-deployease",
     "[deployease] Build strategy: dockerfile (arch=aarch64)\n[deployease] ERROR: Build tool not available: docker"),
    ("21_git_auth_required.log", "git-auth-required", "synthetic-public",
     "[deployease] ERROR: Git clone failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled"),
    ("22_builder_unreachable.log", "builder-unreachable", "synthetic-public",
     "[deployease] ERROR: Builder unreachable: failed to connect to tcp://buildkit:1234"),
    ("23_no_dockerfile_low_conf.log", "no-dockerfile-low-confidence", "synthetic-public",
     "[deployease] ERROR: We could not tell what kind of app this is. Add a Dockerfile or tell us the start command."),
    ("24_root_dir_missing.log", "root-directory-not-found", "synthetic-public",
     "[deployease] ERROR: Root directory 'apps/nope' was not found inside the repository."),
    ("25_registry_push_failed.log", "registry-push-failed", "synthetic-public",
     "error: failed to push registry:5000/app:123: http: server gave HTTP response to HTTPS client"),
    ("26_image_too_large.log", "image-size-exceeded", "synthetic-public",
     "[deployease] ERROR: Image size (1240.0 MB) exceeds 1024 MB limit."),
    ("27_build_context_too_large.log", "build-context-too-large", "synthetic-public",
     "[deployease] ERROR: Build context (150.2 MB) exceeds 100 MB limit."),
    ("28_runtime_agent_rejected.log", "runtime-agent-rejected-spec", "synthetic-public",
     "[deployease] ERROR: Runtime agent rejected spec: image must come from the local registry"),
]


def write_corpus() -> None:
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    labels_path = CORPUS_DIR / "labels.csv"
    with labels_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["filename", "true_rule_id", "source"])
        for filename, rule_id, source, text in CORPUS_CASES:
            (CORPUS_DIR / filename).write_text(text + "\n", encoding="utf-8")
            writer.writerow([filename, rule_id, source])


def evaluate() -> dict[str, object]:
    total = 0
    covered = 0
    correct_top1 = 0
    misses: list[tuple[str, str, str | None]] = []

    labels_path = CORPUS_DIR / "labels.csv"
    with labels_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            total += 1
            text = (CORPUS_DIR / row["filename"]).read_text(encoding="utf-8")
            matches = diagnose_logs(text)
            if matches:
                covered += 1
                pred = matches[0].id
                if pred == row["true_rule_id"]:
                    correct_top1 += 1
                else:
                    misses.append((row["filename"], row["true_rule_id"], pred))
            else:
                misses.append((row["filename"], row["true_rule_id"], None))

    coverage = (covered / total) if total else 0.0
    accuracy = (correct_top1 / total) if total else 0.0
    return {
        "total": total,
        "covered": covered,
        "correct_top1": correct_top1,
        "coverage": coverage,
        "accuracy": accuracy,
        "misses": misses,
    }


if __name__ == "__main__":
    write_corpus()
    stats = evaluate()
    print(
        f"Tier 0 Eval: total={stats['total']} covered={stats['covered']} "
        f"correct_top1={stats['correct_top1']} "
        f"coverage={stats['coverage']:.1%} accuracy={stats['accuracy']:.1%}"
    )
    if stats["misses"]:
        print("Misses:", stats["misses"])

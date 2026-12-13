# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-13 (Week 7)
**Branch:** `week-07` (builds on `week-06`)
**Stack note:** macOS arm64 (M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.

## Done (Weeks 1–7)
- **Weeks 1–6:** Skeleton, auth/RBAC/audit, projects/quotas/wizard, sample+broken apps, safe fetcher, detector, gitleaks, Redis worker/builder, WS logs, `DockerRuntime` L1 hardening, Traefik, hostile test #1.
- **Week 7 (`week-07`):**
  - `env_vars` table + `deployments` history columns (`commit_sha`, `duration_seconds`, `restart_count`) + Alembic `0004_env_vars_and_history.py`.
  - Fernet vault (`backend/app/secrets_vault.py`): encrypt/decrypt, masking, secret redaction in build/runtime logs.
  - Lifecycle API: `start`, `stop`, `restart`, `redeploy`, `rollback`, plus crash-loop backoff (`next_crash_restart_delay`).
  - UI (`ProjectDetailPage.tsx`): masked Env Vars panel, Deployment History + Rollback, plain-language confirm dialogs.
  - Tests (`backend/tests/test_week7.py`). Verified: `ruff check`, `py_compile`, `gitleaks detect --no-git` clean.

## Exact next step
- Start **Week 8** on branch `week-08`: DeployBot Tier 0 (`catalogue.yaml` 25+ rules, matcher with evidence line numbers, UI error card, 20-case failure corpus + `labels.csv`, measured coverage/accuracy in `docs/RESEARCH.md`).

## How to run
- `docker compose up --build` (note: `worker` has no `docker` CLI yet per D10).

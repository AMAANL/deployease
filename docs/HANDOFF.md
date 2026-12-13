# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-13 (Week 8)
**Branch:** `week-08` (builds on `week-07` -> `week-06`)
**Stack note:** macOS arm64 (M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.

## Done (Weeks 1–8)
- **Weeks 1–6:** Skeleton, auth/RBAC/audit, projects/quotas/wizard, sample+broken apps, fetcher, detector, gitleaks, worker/builder, WS logs, `DockerRuntime` L1, Traefik, hostile test #1.
- **Week 7 (`week-07`):** `env_vars` (Fernet encrypted, masked API, redacted in build/runtime logs), `start`/`stop`/`restart`/`redeploy`/`rollback`, deployment history columns + migration `0004`, crash-loop backoff, UI controls, `test_week7.py`.
- **Week 8 (`week-08`):**
  - DeployBot Tier 0: 28 rules in `backend/app/deploybot/catalogue.yaml` (incl. real `docker-tool-missing`), `matcher.py` with 1-based evidence line numbers, `GET /api/deployments/{id}/diagnosis`.
  - Friendly `DeployBotCard.tsx` ("What happened / Why / How to fix / Show log lines") wired into `ProjectDetailPage.tsx`.
  - Failure corpus v1 (`benchmarks/deploy-success/corpus/`, 20 logs + `labels.csv`) + `scripts/eval_deploybot_tier0.py`.
  - **Real measured Tier 0 result:** 20/20 covered (**100.0%**), 20/20 top-1 accurate (**100.0%**), honestly documented in `docs/RESEARCH.md`.
  - Verified: `ruff check`, `py_compile`, `gitleaks detect --no-git` clean.

## Exact next step
- Start **Week 9** (or fix local `worker` Docker CLI / build sandbox decision if you want live `saharacare-ai` container builds now).

## How to run
- `docker compose up --build`
- Eval Tier 0: `python3 scripts/eval_deploybot_tier0.py`

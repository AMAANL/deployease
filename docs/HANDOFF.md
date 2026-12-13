# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-13 (Week 4)
**Branch:** `week-04` (builds on `week-03`)
**Stack note:** macOS arm64 (M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.

## Done (Weeks 1–4)
- **Week 1–3:** Skeleton, auth (`users`, `audit_events`, Argon2, JWT/refresh, RBAC, lockout, rate limit), projects + quotas (SSRF-safe URLs, seed, 3-step wizard UI).
- **Week 4 (`week-04`):**
  - 5 working sample apps (`node-express`, `react-vite`, `python-flask`, `python-fastapi`, `custom-dockerfile`) + 5 broken apps (`sample-apps/broken/*`).
  - Safe shallow git fetcher (`backend/app/fetcher.py`): SSRF URL check, no hooks/submodules/symlinks, size & time limits, temp dir cleanup.
  - Framework detector (`backend/app/detector.py`) + gitleaks scanner (`backend/app/secret_scan.py`, counts & rule IDs only).
  - Unit tests (`backend/tests/test_detector_and_scan.py`).
  - Verified live: all 5 sample apps detected accurately; gitleaks flagged dynamically generated fake key (`['github-pat']`, `leaked? False`); repo scan clean.

## Exact next step
- Start **Week 5** on branch `week-05`: Redis queue + worker, `deployments` state machine, Buildpacks / Dockerfile fallback builder, `registry:2`, WebSocket live logs, and log viewer UI.

## How to run
- `docker compose up --build`
- Push branches to trigger full GitHub Actions CI.

# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-13 (Week 5)
**Branch:** `week-05` (builds on `week-04`)
**Stack note:** macOS arm64 (M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.

## Done (Weeks 1–5)
- **Week 1–4:** Skeleton, auth + RBAC + audit + threat model v0, projects + quotas + wizard, 5 sample + 5 broken apps, safe fetcher, detector, gitleaks scan.
- **Week 5 (`week-05`):**
  - `deployments` table + Alembic `0003_deployments.py` + state machine (`queued -> building -> built -> deploying -> running | failed | stopped`).
  - `builder.py` (Buildpacks with `arm64` Dockerfile fallback, time/log/image limits, local registry push) + `worker.py` (Redis queue + pub/sub, no Docker socket mounted).
  - WebSocket live log stream (`WS /api/ws/deployments/{id}/logs`) + REST endpoints (`/api/projects/{id}/deployments`, `/api/deployments/{id}`).
  - `LogViewer.tsx` (auto-scroll + download), `registry:2` + `traefik:v3.2` + `worker` in `docker-compose.yml` (~2.4 GB cap).
  - Documented temporary build-sandbox risk in `docs/DECISIONS.md` (D10).
  - Verified: `ruff check backend`, `py_compile`, `gitleaks detect --no-git` clean.

## Exact next step
- Start **Week 6** on branch `week-06`: `DockerRuntime` (L1 hardened defaults), Traefik routing (`<slug>.localtest.me`), runtime logs viewer, `SECURITY.md` container hardening section, and hostile fork-bomb/memory test #1.

## How to run
- `docker compose up --build`

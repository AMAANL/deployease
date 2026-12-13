# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-13 (Week 3)
**Branch:** `week-03` (builds on `week-02`, `main` still at green `week-01`)
**Stack note:** macOS arm64 (M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.

## Done (Weeks 1–3)
- **Week 1:** Skeleton, `docker-compose.yml` (~1.9 GB arm64), CI + gitleaks Docker CLI, `ARCHITECTURE.md`, `ROADMAP.md`.
- **Week 2 (`week-02`):** `users` + `audit_events` + Alembic `0001_initial_auth.py`, Argon2, JWT + `HttpOnly` refresh cookie + `token_version` revocation, RBAC (`user`/`admin`), rate limiting + lockout, auth pages, `test_auth.py`, threat model v0 in `docs/SECURITY.md`.
- **Week 3 (`week-03`):** `projects` + `quotas` + Alembic `0002_projects_and_quotas.py`, SSRF-safe `https://github.com/owner/repo` validation, owner isolation, max 3 projects/user quota, `scripts/seed.py`, UI design system (`ui.tsx`), sidebar, project list + empty state, 3-step New Project wizard, project detail page with delete confirm, `test_projects.py`.
- Verified locally: `ruff check backend` passed, `py_compile` passed, `gitleaks detect --no-git` found no leaks.

## Half-done (waiting on you)
- Push `week-02` and `week-03` to GitHub to run full `pytest`, `vitest`, `tsc`, and `vite build` in CI.
- Run `docker compose up --build` and optionally `python ../scripts/seed.py` inside the backend container to demo.

## Exact next step
- Once `week-02` and `week-03` CI are green, merge into `main` and begin **Week 4** (sandboxed builds, Buildpacks `arm64` check / Dockerfile fallback, local registry, WebSocket live logs).

## How to run
- `docker compose up --build`
- Seed demo data: `docker compose exec backend python /app/../scripts/seed.py` (or mount `scripts/`).
- Frontend: `http://localhost:5173` | API docs: `http://localhost:8000/docs`.

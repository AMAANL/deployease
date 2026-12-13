# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-13 (Week 2)
**Branch:** `week-02`
**Stack note:** macOS arm64 (M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.

## Done (Week 2)
- SQLAlchemy 2.x + Alembic setup (`backend/alembic.ini`, `env.py`, `0001_initial_auth.py`).
- `users` table (Argon2 hashing, roles `user`/`admin`, failed attempts, lockout, `token_version`) and `audit_events` table.
- Auth API (`/api/auth/signup`, `/login`, `/refresh`, `/logout`, `/me`) with `HttpOnly` refresh cookie, rate limiting, lockout, and generic failure errors.
- Admin API (`/api/admin/audit-events`, `/api/admin/users/{id}/role`) with role check and audit logging.
- Frontend auth gate (`AuthContext.tsx`, `AuthPage.tsx`, protected home in `App.tsx`, updated `App.test.tsx`).
- Tests in `backend/tests/test_auth.py` (happy path, wrong password + lockout, rate limit, role check, SQLi attempt).
- Threat model v0 written in `docs/SECURITY.md`.
- Verified: `ruff check backend` passed, `py_compile` passed, `gitleaks detect --no-git` found no leaks.

## Half-done
- Live test execution inside Docker/CI (`pytest`, `npm test`, `alembic upgrade head`) pending user run/push.

## Exact next step
- Start **Week 3** on branch `week-03`: `projects` + `quotas` tables, SSRF-safe GitHub URL validation, seed script, design system, sidebar, New Project 3-step wizard, and project detail page.

## How to run
- `docker compose up --build`
- Tests in Docker/CI: `cd backend && pytest -q` and `cd frontend && npm test`.

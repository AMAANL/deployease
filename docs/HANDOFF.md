# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-13 (Week 1)
**Branch:** `week-01`
**Stack note:** macOS arm64 (M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.

## Done
- Saved project brief to `docs/BRIEF.md`.
- Initialized git (`main` + `week-01`), remote `origin` set, `.gitignore` ignores `.env`/secrets.
- Created folder structure (BRIEF section 11) and core docs (`PROGRESS.md`, `DECISIONS.md`, `SECURITY.md`, `RESEARCH.md`).
- Added FastAPI backend (`/` + `/health`), provider interfaces, pytest test, arm64 Dockerfile (`ruff check` passed).
- Added React + TS + Vite + Tailwind frontend, Vitest test, arm64 Dockerfile.
- Added `docker-compose.yml` (Postgres 16, Redis 7, backend, frontend; all arm64, hard cap ~1.9 GB RAM) and `.dockerignore` files.

## Half-done
- Week 1 tasks remaining: GitHub Actions CI, `ARCHITECTURE.md`, `ROADMAP.md`, `README.md`.

## Exact next step
- Add `.github/workflows/ci.yml` running backend lint/tests, frontend lint/tests/build, and gitleaks secret scan on every push.

## How to run
- Once OrbStack is installed: `docker compose up --build` (frontend: `http://localhost:5173`, API docs: `http://localhost:8000/docs`).
- Not yet run locally because `docker` is not installed on this Mac yet.

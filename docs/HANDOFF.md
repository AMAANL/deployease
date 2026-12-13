# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-13 (Week 6 — Milestone!)
**Branch:** `week-06` (builds on `week-05` -> `week-04` -> `week-03` -> `week-02` -> `main`)
**Stack note:** macOS arm64 (M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.

## Done (Weeks 1–6)
- **Week 1:** Skeleton, `docker-compose.yml` (arm64, ~2.4 GB cap now with registry + traefik + worker), CI + gitleaks Docker CLI, `ARCHITECTURE.md`, `ROADMAP.md`.
- **Week 2 (`week-02`):** Auth (`users`, `audit_events`, Argon2, JWT + `HttpOnly` refresh, RBAC, rate limit, lockout) + threat model v0.
- **Week 3 (`week-03`):** Projects CRUD + quotas (max 3/user) + SSRF-safe GitHub URL check + seed + 3-step wizard UI.
- **Week 4 (`week-04`):** 5 sample apps + 5 broken apps, safe shallow fetcher, framework detector, gitleaks scan (counts only).
- **Week 5 (`week-05`):** `deployments` state machine, Redis queue + worker, Buildpacks/Dockerfile fallback builder, `registry:2`, WS live logs, `LogViewer.tsx`, DECISIONS D10.
- **Week 6 (`week-06`):** `DockerRuntime` L1 hardened defaults (non-root, read-only FS, tmpfs, cap-drop ALL, no-new-privileges, seccomp default, memory/CPU/PIDs caps, isolated network, no docker.sock/host mounts), Traefik labels (`<slug>.localtest.me`), runtime logs/stop/restart API + UI wiring, `SECURITY.md` Container hardening table, hostile test #1 (`benchmarks/hostile/fork-bomb-and-oom/`).
- Verified locally: `ruff check backend`, `py_compile`, `gitleaks detect --no-git`, detector live test (5/5 + fake secret caught), L1 flags check (`OK`).

## Demo steps (record 2-min screen capture!)
1. `git push -u origin week-04 week-05 week-06` (check CI green).
2. `docker compose up --build` (frontend `http://localhost:5173`, API docs `http://localhost:8000/docs`).
3. Create a project pointing to a sample app, click **Deploy**, watch live logs, then open `<slug>.localtest.me`.
4. Run hostile test #1 from `docs/SECURITY.md` (`fork` blocked by `--pids-limit 64`; `memory` OOM-killed with exit `137`).

## Exact next step
- Begin **Week 7** (encrypted env vars, secret redaction in logs, deeper L1/network/SSRF isolation).

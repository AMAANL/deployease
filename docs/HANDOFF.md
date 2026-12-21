# DeployEase — Handoff (keep under 60 lines)

**Updated:** 2026-12-21 (Week 9A Complete)
**Branch:** `integration/week-09a` (branched from `week-08`, NOT pushed — user pushes via SSH)
**Stack note:** macOS arm64 (M2), 8 GB RAM, OrbStack Docker 29.8.2, no `/dev/kvm`.

## Done (Week 9A)
- **Phase 0:** Removed `create_all()`, wired `alembic upgrade head` on backend start, copied `alembic.ini` + `alembic/` into image, added `test_migrations.py`, switched frontend Dockerfile/CI to `npm ci`. Verified fresh DB boot (`0001 -> 0004`).
- **Phase 1:** Privilege-separated stack: rootless `buildkit` (`v0.18.2`, `build-net`, `buildctl` in worker), `runtime-agent` (ONLY holder of `docker.sock`, strict `DeploySpec`, forces L1), read-only `docker-socket-proxy` for `traefik:v3.6`. Idle RAM: **~346 MiB** across all 10 containers.
- **Phase 2:** Generated Dockerfiles (`dockerfile_gen.py`) for Node/Vite/Python/static without a Dockerfile + validated `start_command_override` (exec form, no shell metacharacters).
- **Phase 3:** Monorepo `root_directory` (`root_dir.py`, migration `0005`), blocks `..`/absolute/symlink escape. Added UI field in `NewProjectWizard.tsx`.
- **Phase 4:** Single-use 30s Redis WS tickets (`ws_tickets.py`, rejects `?token=`), `ScrubbingLogFilter` (`log_scrubber.py`), generic 500 handler.
- **Phase 5:** Added 7 new DeployBot Tier 0 rules; re-ran eval (`28/28` coverage & top-1 accuracy on author-written sanity corpus).
- **Phase 6:** `scripts/smoke_test.sh` passed **5/5** (`node-express`, `react-vite`, `python-flask`, `python-fastapi`, `custom-dockerfile`) over `http://<slug>.localtest.me`. Cached deploy: **4.08 s**. `docker inspect` confirmed all L1 flags.

## Open / honest gaps
- `build-net` allows outbound DNS/HTTPS so BuildKit can pull base images (no access to `postgres`/`redis`/`runtime-agent`/`socket-proxy`).
- `gitleaks` binary is not yet installed inside the `worker` container (logs `"gitleaks is not installed in this environment."`).
- Unseen real-world no-Dockerfile repo test, pytest `e2e` marker, and live hostile-container verification were not re-run in this session.
- Push `integration/week-09a` from your terminal (SSH passphrase required).

## Exact next step
- **Week 9 per BRIEF:** Supply chain scans (`Trivy`, `Syft` SBOM, `gitleaks` inside worker) + plain-language **Security Score (A–F)**.

## How to run
- `docker compose down -v && docker compose up --build -d && bash scripts/smoke_test.sh`

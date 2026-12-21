# DeployEase — Decisions Log

| # | Date | Decision | Why / Trade-off |
|---|---|---|---|
| D1 | 2026-12-13 | **Local Docker runtime: OrbStack** | Lighter RAM/disk footprint than Docker Desktop on an 8 GB M2 Mac (arm64). |
| D2 | 2026-12-13 | **Keep local stack under ~3 GB RAM** | 8 GB total RAM; Ollama and k3s run only on demand, never inside default `docker compose up`. |
| D3 | 2026-12-13 | **All base images must be `arm64`-compatible** | Developer machine is Apple Silicon (`arm64`). Buildpacks `arm64` support will be checked in Week 4; Dockerfile fallback is the guaranteed path. |
| D4 | 2026-12-13 | **No `/dev/kvm` on macOS — defer L2/L3 tests to Week 19** | Local Mac runs L1 hardened containers. gVisor (`runsc`) and microVM (Firecracker/Kata) benchmarks run on a Linux VM in Week 19. |
| D5 | 2026-12-13 | **Domain & HTTPS: free options only** | Use `localtest.me` locally; Cloudflare Tunnel or student-pack domain later in Week 18. |
| D6 | 2026-12-13 | **GitHub Student Pack status: TBD** | Confirm eligibility before Week 18 cloud demo planning. Dev stays 100% local regardless. |
| D7 | 2026-12-13 | **DeployBot LLM strategy: Tier 0 rules first, Gemini free tier opt-in** | Keeps cost \$0 and privacy high; local Ollama remains supported behind `LLMProvider` for machines with more RAM. |
| D8 | 2026-12-13 | **Primary research lean: A (prompt-injection-resistant DeployBot)** | Secondary: B (idle ladder). Final lock-in happens in Week 12 after literature review. |
| D9 | 2026-12-13 | **Secrets hygiene before first commit** | `.gitignore` excludes `.env`/keys; `.env.example` only; `gitleaks` runs in GitHub Actions on every push. |
| D10 | 2026-12-13 | **Temporary build sandbox limit & CNB arm64 fallback** | Until the full isolated builder (gVisor/microVM) is tested on a Linux VM in Week 19, keep builds restricted to **our own trusted sample apps**. On `arm64`, Dockerfile fallback is used whenever `pack` is missing or lacks an `arm64` builder. |
| D11 | 2026-12-21 | **Every model change needs a migration in the same commit** | Removed `Base.metadata.create_all()` from app startup; backend runs `alembic upgrade head` on boot and `test_migrations.py` checks schema drift. |

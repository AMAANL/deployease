# DeployEase — 24-Week Roadmap

> **Please review and approve this roadmap** (or tell me any week you want to reorder).

Each week ends with a working demo, green CI, and an updated `docs/HANDOFF.md`. Hardware note: local dev stays on macOS `arm64` (8 GB RAM, <3 GB Compose stack); Linux-only isolation tests happen in Week 19.

| Week | Focus | BRIEF Sections | Concrete Deliverable |
|---|---|---|---|
| **1** | Skeleton & shared plan | 0, 1, 3, 4, 11, 12 | Folder structure, `docker-compose.yml` (~1.9 GB), CI + gitleaks, `ARCHITECTURE.md`, `ROADMAP.md` |
| **2** | Auth & projects | 2, 3, 4 | SQLAlchemy + Alembic migrations, sign-up/login (JWT), projects CRUD API + UI |
| **3** | Ingestion & job queue | 2, 4 | GitHub URL / ZIP upload, framework auto-detect (Node, React, Python, Dockerfile), Redis queue + worker |
| **4** | Builds & live logs | 2, 4, 5 | Sandboxed builder (check Buildpacks `arm64`; Dockerfile fallback), `registry:2`, WebSocket live logs |
| **5** | Routing & lifecycle | 2, 3, 4 | Traefik + `DnsProvider` (`localtest.me`), deployment history, start/stop/redeploy/rollback |
| **6** | Env vars & runtime logs | 2, 5 | Encrypted env vars at rest, secret redaction in logs, runtime log viewer, basic CPU/RAM limits |
| **7** | L1 hardened isolation | 5 | `RuntimeProvider` (Docker L1): non-root, seccomp, drop all caps, read-only FS, PID/CPU/RAM limits |
| **8** | Network isolation & audit | 5 | Per-project Docker networks, deny-by-default egress, block `169.254.169.254` (SSRF), audit log |
| **9** | Supply chain & score v1 | 5 | Trivy image scan, Syft SBOM, repo gitleaks scan, plain-language Security Score (A–F) |
| **10** | DeployBot Tier 0 | 7 | Rule catalogue for common beginner failures + read-only tools (`get_logs`, `get_config` masked) |
| **11** | DeployBot Tier 1 | 7 | Log preprocessing, strict JSON schema, evidence-line check, `LLMProvider` (Gemini opt-in / Ollama stub) |
| **12** | Injection defense & research lock | 7, 10 | Prompt-injection defenses + log-wrapping + caching; **pick final primary paper focus** (lean: A) |
| **13** | Idle start v1 (sleep ladder) | 6 | Awake → Frozen → Stopped states, activator proxy, friendly "Waking up…" auto-refresh page |
| **14** | Idle start v2 (smart) | 6 | Health-probe exclusion, per-project policy (Always on / N min / Smart adaptive), wake-delay UI |
| **15** | Beginner dashboard v1 | 8 | Traffic-light status, plain-language metrics, sentence timeline, "What should I do?" cards |
| **16** | k3s & git automation | 2, 3, 4 | `RuntimeProvider` for k3s (on demand), GitHub webhook auto-deploy, preview deployments |
| **17** | Add-ons & abuse controls | 2, 5 | One-click Postgres DB add-ons (per-project roles), quotas, miner heuristics, admin kill switch |
| **18** | Free-cloud demo server | 9 | Deploy control plane to Azure/Oracle VM + Neon DB + Cloudflare Tunnel/HTTPS **[VERIFY tiers]** |
| **19** | Linux VM isolation tests | 5, 10 | Test L2 gVisor (`runsc`) & L3 microVM (if `/dev/kvm`) + hostile-app suite (`benchmarks/hostile/`, **E3**) |
| **20** | DeployBot benchmarks | 7, 10 | Injection test suite with defenses toggled (**E7**) + accuracy/cost/latency vs LogSage dataset (**E6**) |
| **21** | Performance benchmarks | 6, 10 | Idle policy replay & cold-start (**E1**), autoscaling (**E2**), Buildpacks vs Dockerfile (**E4**) |
| **22** | Field & user studies | 8, 10 | 30+ beginner repo deploy study & failure taxonomy (**E5**) + 3–5 beginner usability sessions (**E8**) |
| **23** | Polish & hardening | 0, 5, 8 | Bug fixes, accessibility/mobile pass, screenshots/demo video, final `pip-audit` & security review |
| **24** | Final release & paper | 0, 10 | Final paper/report draft, fresh-clone reproduce test, merge `week-24` → `main`, tag `v1.0` |

## Research alignment

- **Primary lean (A):** Weeks 10–12 + 20 build and evaluate prompt-injection-resistant DeployBot (**E6, E7**).
- **Secondary lean (B):** Weeks 13–14 + 21 build and evaluate the freeze-first idle ladder (**E1, E2**).
- **Supporting:** Weeks 7–9 + 19 (Security Score + **E3**), Week 15 + 22 (Dashboard + **E5, E8**).

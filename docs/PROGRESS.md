# DeployEase — 24-Week Progress Checklist

See [ROADMAP.md](./ROADMAP.md) for details on each week.

- [x] **Week 1:** Running skeleton, folder structure, Docker Compose, CI, architecture & roadmap docs
- [x] **Week 2:** Auth (sign-up/login), database schema + Alembic migrations, roles, rate limiting, lockout, audit log, threat model v0
- [x] **Week 3:** Projects CRUD, quotas (max 3/user), SSRF-safe GitHub URL validation, seed script, design system, 3-step wizard UI
- [x] **Week 4:** Sample apps (5 working + 5 broken), safe shallow fetcher, framework detector, gitleaks repo scan (counts only)
- [x] **Week 5:** Redis queue + worker, deployments state machine, Buildpacks/Dockerfile builder, local registry, WebSocket live logs, LogViewer UI
- [x] **Week 6:** `DockerRuntime` (L1 hardened defaults), Traefik routing (`<slug>.localtest.me`), runtime logs viewer, `SECURITY.md` container hardening, hostile test #1 (fork bomb + OOM)
- [x] **Week 7:** App lifecycle (start/stop/restart/redeploy/rollback), deployment history, Fernet-encrypted `env_vars` (masked + redacted), crash-loop backoff
- [x] **Week 8:** DeployBot Tier 0 (28-rule `catalogue.yaml`, matcher with evidence lines, `/diagnosis` API, `DeployBotCard` UI, 20-case corpus v1, coverage/accuracy in `RESEARCH.md`)
- [ ] **Week 9:** Supply chain (Trivy, Syft SBOM, gitleaks repo scan, Security Score A–F v1)
- [ ] **Week 10:** DeployBot Tier 0 (beginner failure rule catalogue + read-only tools)
- [ ] **Week 11:** DeployBot Tier 1 (log preprocessing, strict JSON, evidence check, Gemini opt-in / Ollama interface)
- [ ] **Week 12:** DeployBot prompt-injection defenses + **lock primary research focus**
- [ ] **Week 13:** Idle start v1 (Awake → Frozen → Stopped ladder + activator proxy + wake page)
- [ ] **Week 14:** Idle start v2 (smart/adaptive timeout + health-probe exclusion + metrics)
- [ ] **Week 15:** Beginner dashboard v1 (traffic light, plain-language metrics, timeline, "What should I do?" cards)
- [ ] **Week 16:** Kubernetes (`RuntimeProvider` for k3s on demand), webhooks auto-deploy, preview deploys
- [ ] **Week 17:** One-click DB add-ons, quotas, abuse controls (miner heuristics), admin panel
- [ ] **Week 18:** Free-cloud demo deployment (Azure/Oracle + Neon + Cloudflare Tunnel/HTTPS) **[VERIFY tiers]**
- [ ] **Week 19:** Linux VM isolation tests (L2 gVisor / L3 microVM if `/dev/kvm`) + hostile-app suite (E3)
- [ ] **Week 20:** Injection benchmark suite (E7) + DeployBot accuracy/cost evaluation (E6)
- [ ] **Week 21:** Idle start & autoscaling benchmarks (E1, E2) + build time benchmark (E4)
- [ ] **Week 22:** 30+ repo deploy-success study & taxonomy (E5) + beginner usability study (E8)
- [ ] **Week 23:** Polish, bug fixes, docs, demo video/screenshots, security audit
- [ ] **Week 24:** Final report/paper draft, reproduce-from-scratch check, release v1.0

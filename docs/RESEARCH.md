# DeployEase — Research Notes

Current lean (see [DECISIONS.md](./DECISIONS.md) D8):
- **Primary candidate:** A — Prompt-injection-resistant log assistant (DeployBot) for beginner PaaS.
- **Secondary candidate:** B — Freeze-first idle ladder + adaptive timeout on commodity hardware.
- **Final selection:** Week 12.

## Week 9A — Privilege Separation & Real E2E Measurements (Apple Silicon M2, 8 GB RAM, OrbStack)

- **Architecture:** `backend` and `worker` hold **zero** `/var/run/docker.sock` mounts. Builds go over `build-net` via `buildctl` to rootless `moby/buildkit:v0.18.2-rootless` (no `privileged: true`, no host mounts, 1.5 GB cap). Runtime goes over internal `runtime-net` to `runtime-agent` (strict Pydantic `DeploySpec`, shared secret, forces L1 hardening). Traefik uses read-only `tecnativa/docker-socket-proxy:0.3.0`.
- **Measured idle RAM (all 10 containers):** **345.7 MiB (~0.34 GB)** — well under the 3.5 GB budget.
- **Measured cached deploy time (`sample-apps/node-express`):** **4.08 s** (clone → detect → BuildKit cached build → push → `runtime-agent` hardened start).
- **Measured disk usage (`docker system df`):** Images **2.65 GB** (10 active), Volumes **923 MB**, Build Cache **3.22 GB**.
- **Smoke test (`scripts/smoke_test.sh`):** **5/5 PASS** (`node-express`, `react-vite`, `python-flask`, `python-fastapi`, `custom-dockerfile`) over `http://<slug>.localtest.me`.
- **Verified L1 container hardening (`docker inspect de-app-gate1-node`):**
  `User=10001:10001 ReadOnly=true CapDrop=[ALL] SecOpt=[no-new-privileges:true] Privileged=false Mem=268435456 MemSwap=268435456 PidsLimit=64 Binds=[]`.

## Week 8 & 9A — DeployBot Tier 0 Evaluation (Author-Written Sanity Corpus)

- **Catalogue size:** **35** deterministic regex rules (`backend/app/deploybot/catalogue.yaml`) after adding Phase 5 rules (`git-auth-required`, `builder-unreachable`, `no-dockerfile-low-confidence`, `root-directory-not-found`, `registry-push-failed`, `build-context-too-large`, `runtime-agent-rejected-spec`).
- **Corpus:** `benchmarks/deploy-success/corpus/` (28 sanitized logs + `labels.csv`).
- **Measured result (2026-12-21, Python 3.13):**
  - Total cases: **28**
  - Coverage: **28 / 28 (100.0%)**
  - Top-1 accuracy: **28 / 28 (100.0%)**
- **Honest caveat:** This corpus is author-written alongside the rule catalogue and is **only a sanity check**, not a real-world generalization claim. Real unseen-repo evaluation (30+ repos + LogSage 367-case dataset) happens in Weeks 20–22 (**E5, E6**).

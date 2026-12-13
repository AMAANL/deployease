# DeployEase v2 — PROJECT BRIEF
*(Paste this once in Week 1. The agent saves it as `docs/BRIEF.md`. Every weekly prompt tells the agent to re-read only the sections it needs.)*

Facts about prices, free tiers and papers were checked in December 2026 and WILL drift. Where marked **[VERIFY]**, the agent must tell me to double check the live page before relying on it.

---

## 0. HOW THIS WORKS (read first)

- I have a **weekly usage limit** in Antigravity. I will give you ONE weekly prompt each week (24 weeks). You must make steady progress inside one week's limit and leave the project in a clean, resumable state.
- **Resumability rules (non-negotiable):**
  1. After EVERY finished task: run its tests, commit with a clear message, and update `docs/HANDOFF.md` (what is done, what is half-done, exact next step, how to run it).
  2. Never leave the main branch broken. Work on a branch `week-NN`; merge only when tests pass.
  3. If you sense you are running low on limit, stop starting new tasks. Finish the current one, commit, write HANDOFF.md, and tell me what to paste next week.
- **Token-saving rules:** read only `docs/BRIEF.md` (needed sections), `docs/HANDOFF.md` and the files for the current task; do not re-read the whole repo; keep chat replies short and put long explanations in `docs/`; prefer small diffs over rewriting files; run targeted tests, not the full suite, until the end of a task; ask me before big refactors.
- **Priority order inside a week:** (1) acceptance tests of the week, (2) documentation, (3) polish. Skip polish rather than skip tests.

## 1. MY SITUATION AND HOW YOU TALK TO ME

I am a developer but a **beginner in cloud, Docker, Kubernetes and security**. Budget is **zero**. Explain simply (one-line analogy for every new term), give exact commands and what I should see, tell me what went wrong in plain words when something fails, and give 2–3 options with a recommendation for any real decision. Be honest: if something cannot be done for free or is risky, say so. Never claim something works unless you ran it.

## 2. PRODUCT VISION

**DeployEase** lets a person with little technical skill put an app online in a few clicks: paste a GitHub URL, watch live build logs, get a live URL, and understand what is happening through a friendly dashboard. Four differentiators make it special (and paper-worthy):

| # | Differentiator | One-line pitch |
|---|---|---|
| A | **Security by default** | Safe to run strangers' code; every project gets a plain-language security score |
| B | **Idle start (sleep and wake)** | Apps sleep when unused and wake fast; saves free-tier resources |
| C | **DeployBot** | AI assistant that reads build/runtime logs and explains errors to beginners, safely |
| D | **Beginner dashboard** | Traffic-light health, plain-language metrics, "what should I do?" cards |

Core features (from v1): sign-up/login, projects, GitHub or ZIP deploy, framework auto-detect (Node, static/React, Python, Dockerfile), live build logs, unique URL per project, deployment history, start/stop/redeploy/rollback, encrypted env vars, runtime logs, resource limits, webhooks auto-deploy, preview deployments, one-click DB add-ons, admin panel.

## 3. HARD CONSTRAINTS

1. 100% free: open-source tools, free tiers, student credits, or my laptop. Ask me before anything that needs a credit card or could bill me.
2. Local-first: everything runs with `docker compose up`. Cloud hosting is added later (Week 18).
3. No secrets in code or git. `.env.example` only. Add secret scanning (gitleaks) to CI.
4. Provider abstractions so free services can be swapped: `RuntimeProvider` (Docker, Kubernetes), `LLMProvider` (Gemini, Groq, local Ollama), `StorageProvider`, `DnsProvider`.
5. Always keep a working demo at the end of each week.

## 4. STACK (use unless I approve a change)

React + TypeScript + Vite + Tailwind | FastAPI (Python) | PostgreSQL + SQLAlchemy + Alembic | Redis (queue, pub/sub) | background worker (RQ/Celery) | Docker | Cloud Native Buildpacks + Dockerfile fallback | local registry (registry:2) | Traefik | k3s (Week 15+) | Prometheus/cAdvisor + custom charts | WebSockets for live logs | pytest, Vitest, Playwright | GitHub Actions | Trivy, Syft (SBOM), cosign, gitleaks, pip-audit.

## 5. DIFFERENTIATOR A — SECURITY BY DEFAULT (the main selling point)

**Why this matters (evidence to cite in docs and paper):**
- In Nov 2025 three high-severity runc flaws (CVE-2025-31133, CVE-2025-52565, CVE-2025-52881) allowed full container breakouts; the CNCF write-up says multi-tenant platforms where users supply their own images or Dockerfiles are the risky case, and patched runc versions are 1.2.8, 1.3.3, 1.4.0-rc.3 **[VERIFY latest]**.
- A public exploit for a Linux kernel use-after-free (reported as CVE-2026-80521, Sept 2026) lets a process in a standard container escape on affected Ubuntu kernels; hosted platforms running untrusted code are called out as exposed **[VERIFY patch status]**.
- Lesson: shared-kernel containers alone are not a safe boundary for strangers' code. Our design is **defense in depth**.

**Security layers to build (each is a measurable feature):**
1. **Isolation ladder** (project setting, default = strongest available): L1 hardened container (rootless, user namespaces, seccomp, all capabilities dropped, read-only root, PID/CPU/RAM limits) → L2 gVisor (`runsc`) → L3 microVM (Firecracker/Kata) only if `/dev/kvm` exists on the host. Auto-detect what the host supports and tell me honestly.
2. **Sandboxed builds:** the build step runs untrusted Dockerfiles/scripts, so it gets its own isolated builder (rootless BuildKit inside gVisor or a VM), no registry credentials, no host mounts, no Docker socket, time/size limits, network allow-list. Keep runc/containerd patched and show versions on the admin page.
3. **Network:** deny-by-default egress per project; block cloud metadata address 169.254.169.254 and internal ranges (SSRF); per-project isolated networks; apps cannot reach the platform DB.
4. **Supply chain:** Trivy image scan, SBOM with Syft, optional cosign signature, gitleaks scan of the repo (warn beginners about leaked keys).
5. **Secrets:** encrypted at rest, never shown again, never sent to the AI, redacted from logs.
6. **Abuse controls:** quotas, rate limits, crypto-miner heuristics (sustained 100% CPU), auto-pause suspicious apps, admin kill switch, audit log.
7. **Security Score (A–F) per project**, shown in plain language: "Your app runs as a normal user (good). It has 2 outdated libraries with known problems (fix: update X)."
8. **Hostile-app test suite** in `benchmarks/hostile/`: fork bomb, memory hog, port scan of internal network, metadata endpoint fetch, writing to host mounts, reading other tenants' files, crypto-miner pattern, malicious Dockerfile mounts. Every one must be contained and logged. Results become a paper table.

## 6. DIFFERENTIATOR B — IDLE START (SLEEP AND WAKE)

**Goal:** free hardware is tiny, so idle apps must cost almost nothing, and the first visitor after a sleep must not be confused or timed out.

**Design — three sleep states (the "sleep ladder"):**
- **Awake** → **Frozen** (container paused with the cgroup freezer; memory kept; wakes in milliseconds) after a short idle time → **Stopped** (container stopped, memory freed; wakes in seconds) after a longer idle time. Optional experimental **Snapshot** state (checkpoint/restore with CRIU or microVM snapshot) only if the host supports it.
- **Activator proxy:** sits in front of every app. If the app is asleep, it holds the request, wakes the app, then forwards it; if wake takes longer than a few seconds, it shows a friendly "Your app is waking up…" page that auto-refreshes.
- **Idle detection that cannot be fooled:** health checks and platform probes must NOT count as traffic (otherwise apps never sleep). Count only real requests.
- **Per-project policy:** "Always on", "Sleep after N minutes", or "Smart" (adaptive timeout learned from that app's traffic pattern).
- **Honest UI:** dashboard shows state (Awake/Sleeping), last wake time, "typical first-visit delay: 1.2 s".

**Why it is research-worthy:** published work shows cold starts are still a main bottleneck and that keeping warm costs resources; a small-platform "freeze-first" ladder plus adaptive timeout, measured on real traces, is a reasonable contribution. Industry shows the idea works (e.g., Koyeb describes eBPF-based idle detection and snapshot wake; AWS Lambda MicroVMs suspend after inactivity and resume from Firecracker snapshots), so we position ours as an open, measured, beginner-friendly implementation on commodity hardware.

## 7. DIFFERENTIATOR C — DEPLOYBOT (SAFE AI LOG ASSISTANT)

**What it does for a beginner:** reads build logs and runtime logs and replies in plain language: *what went wrong, why, how to fix it (numbered steps), how sure it is, and which log lines prove it.* Also answers questions like "why is my app slow?" from the project's logs, metrics and deploy history.

**Architecture (hybrid, cheap, and safe):**
1. **Tier 0 — rule catalogue:** regex/pattern library of common beginner failures (missing start script, wrong port, module not found, out-of-memory, wrong Node/Python version, missing env var, build timeout, lockfile mismatch). Instant, free, deterministic. Grow it every week from real failures.
2. **Tier 1 — LLM only if Tier 0 is unsure:** token-efficient preprocessing (strip noise, keep error-relevant lines plus context, dedupe, truncate), then the model must return **strict JSON** (summary, root_cause, fix_steps, confidence, evidence_line_numbers). Validate the JSON; reject answers whose evidence lines do not exist in the log.
3. **Read-only tools only:** `get_logs`, `get_metrics`, `get_deploy_history`, `get_config` (secrets masked). **No shell, no network, no write tools.** Suggested code fixes are shown as a *diff for the human to approve*; applying a fix (e.g., opening a pull request) is a separate, explicit, human-approved action.
4. **Free LLM providers behind `LLMProvider`:** Google Gemini API free tier, Groq free tier, or local Ollama; limits and data-use terms change often **[VERIFY in each provider's current docs]**. Free tiers may use prompts for training, so redact secrets/emails/tokens before sending and make cloud-LLM use opt-in per user; local Ollama is the privacy default. Cache answers by log fingerprint to save quota.
5. **Rendering safety:** treat model output as untrusted text; render as plain text/markdown with HTML escaped.

**The security twist (this is the paper angle):** logs are written by untrusted apps, so a log line can contain instructions aimed at the AI. Recent papers show this is real: LogJack (arXiv 2604.15368) injected payloads through cloud logs and CI/CD output into LLM debugging agents, with remote code execution succeeding on 6 of 8 models when the agent could run commands; GitInject (arXiv 2606.09935) showed all tested AI CI/CD providers vulnerable to at least one attack class by default; the "Clinejection" incident (Feb 2026) chained an injected GitHub issue title into a supply-chain compromise. Our defenses: no execution tools, log content wrapped and labeled as data, instruction-pattern filtering, output schema validation, evidence checking, least-privilege design, and an **injection test-suite** (`benchmarks/injection/`) measuring attack success with and without each defense.

**Evaluation:** accuracy of root cause vs a labelled failure set (our own 30+ real beginner repos + the public 367-case CI/CD failure dataset released with LogSage, arXiv 2506.03691), cost (LLM calls avoided by Tier 0), latency, and injection robustness.

## 8. DIFFERENTIATOR D — BEGINNER MONITORING DASHBOARD (PER USER, PER PROJECT)

Design for someone who has never seen Grafana.
- **Traffic light** per project: 🟢 "Running fine", 🟡 "Sleeping (wakes in ~1 s)" / "Slow", 🔴 "Has a problem — here is why" (link to DeployBot answer).
- **Plain-language numbers:** "Visitors today", "Average speed: fast/OK/slow (with ms in small text)", "Memory: 40% of your free limit", "Errors in last hour".
- **Timeline** of events in sentences: "10:02 Deployed commit a1b2c3 ✔ · 10:40 App went to sleep · 11:05 Woke up for a visitor".
- **"What should I do?" cards:** ranked suggestions (e.g., "Your app uses 90% memory: reduce X or upgrade limit").
- **Security card** with the A–F score and top 3 fixes.
- **Quota bars:** how much of the free quota is used (projects, RAM, build minutes, AI questions).
- **Explain this graph** button (uses DeployBot).
- **Alerts** in simple language (in-app first; optional email/Discord later).
- **Accessibility and mobile-friendly layout.** Test with 3–5 real beginners and record what confused them (good evidence for the paper's user study).

## 9. FREE-CLOUD PLAYBOOK (checked Dec 2026 — **[VERIFY]** each before use)

Principle: develop on my laptop; use free cloud only for a small "demo server" in Week 18. Always set a budget alert; never leave a card-attached account without alerts. Prefer resources that stop at zero rather than ones that start billing.

| Resource | What was found | Notes for us |
|---|---|---|
| **GitHub Student Developer Pack** | Official page lists Microsoft Azure ($100 credit + 25+ free services, no credit card, for students 18+). A third-party tracker says DigitalOcean's $200 credit left the pack after 31 July 2026 | Verify eligibility with my college email; **do not plan around DigitalOcean credit** |
| **Microsoft Azure for Students** | $100 credit, no card required (per official GitHub page) | Good for one small VM + Azure DB for the demo server. Use auto-shutdown and a spending cap |
| **Oracle Cloud Always Free (Arm)** | Reports (InfoQ, Oracle community) say the Always Free Arm allowance was cut from 4 OCPU/24 GB to **2 OCPU/12 GB from 15 June 2026**; instances over the limit are disabled and later deleted; sign-up needs a card for identity check; some Oracle doc pages still show old numbers | Plan for 2 OCPU/12 GB. Check availability and region; keep a backup plan if sign-up fails |
| **Free managed Postgres** | Neon free: scale-to-zero (auto-suspend reported at ~5 min), compute-hour cap (reported 100 CU-hours/month on 2026-12-05), storage figures differ by source (0.5–1 GB). Supabase free: pauses after a week of inactivity. Turso free: ~5 GB (SQLite-based) | Use Neon free for the **platform control database** in the demo (needs no VM RAM). User-project DB add-ons run on our own Postgres with per-project roles |
| **LLM APIs (for DeployBot)** | Gemini API free tier has per-day/per-minute caps that vary by model and change often; Groq free tier reported ~14,400 requests/day on some models; Ollama local is unlimited | Check current limits in AI Studio/Groq console. Always keep Tier 0 rules + local Ollama as fallback |
| **Public URL and HTTPS** | Cloudflare Tunnel and free wildcard-DNS services (nip.io, sslip.io, localtest.me for local) are commonly used | **[VERIFY]** terms; free domain from the student pack (Namecheap .me was listed historically) gives real HTTPS via Let's Encrypt |
| **CI** | GitHub Actions free minutes for public repos | Keep the repo public or watch minutes |

**Deployment topology for the demo (Week 18):** one small VM (Azure or Oracle) running the control plane + worker + Traefik; Neon for the control DB; Cloudflare Tunnel or domain for HTTPS; a **second** free VM as an optional extra worker node. Everything else (development, benchmarks) stays local.

## 10. RESEARCH PLAN (what makes this paper-worthy)

Pick ONE primary contribution by Week 12 and make the others supporting features. Candidate gaps (the agent must do a fresh literature check before we claim novelty):

1. **Prompt-injection-resistant log assistant for beginner PaaS** — builds on LogSage/LogJack/GitInject; measurable attack success rate and repair accuracy.
2. **Freeze-first idle ladder + adaptive timeout on commodity hardware** — builds on cold-start/keep-alive work; measure cold-start latency, memory-seconds saved, and wake success on real traces.
3. **Security-by-default hosting with a hostile-app benchmark and beginner-readable score** — builds on container-escape and isolation studies; measure containment across L1/L2/L3 isolation.
4. **Empirical taxonomy of beginner deployment failures** and a rules+LLM hybrid vs LLM-only (accuracy, cost, latency).

**Experiments (all scripted, CSV outputs, hardware recorded):**
E1 cold-start vs idle policy (fixed timeout vs adaptive vs always-on; replay the Azure Functions 2019 trace used in prior work plus synthetic bursts) · E2 autoscaling policy comparison (k6/locust) · E3 isolation comparison (runc-hardened vs gVisor vs Firecracker/Kata if possible: startup, memory overhead, latency, containment of hostile suite) · E4 build time (buildpacks vs Dockerfile, cached vs not) · E5 deployment-success study on 30+ public repos with failure taxonomy · E6 DeployBot accuracy/cost/latency · E7 injection attack success with each defense toggled · E8 beginner usability test (3–5 people, think-aloud, SUS questionnaire).

**Reading list (agent: fetch abstracts, summarize in `docs/RESEARCH.md`, and keep a BibTeX file):**
- *Idle/cold start:* Spice, "Taming Serverless Cold Starts Through OS Co-Design" (arXiv 2509.14292) · "Rethinking Process Snapshots for Near-Warm Serverless Cold Starts" (OSDI 2026) · FaaSnap (EuroSys 2022) · SnapFaaS (arXiv 2109.13319) · Squeezy (EuroSys 2026, arXiv 2411.12893) · "Taming Cold Starts: Proactive Serverless Scheduling with MPC" (arXiv 2508.07640) · WarmFlex (SmartCloud 2026) · "Green or Fast?" (arXiv 2602.23935) · "The High Cost of Keeping Warm" (arXiv 2509.03104) · "Cold-Start Anti-Patterns and Refactorings in Serverless Systems" (arXiv 2512.16066) · "Adaptive Serverless Resource Management via Slot-Survival Prediction" (arXiv 2604.05465).
- *Security/isolation:* CNCF "runc container breakout vulnerabilities" overview (Nov 2025) · "Escaping Isolation: VM and Container Breakout Vulnerabilities" (ODU, 2026) · survey of secure container isolation (gVisor, Kata, Firecracker) · Firecracker/gVisor/LXC comparative study (ACM, 2020) · Linux Journal report on CVE-2026-80521.
- *AI log analysis and repair:* LogSage (arXiv 2506.03691) · CI-Repair-Bench (arXiv 2604.27148) · PhantomRun (MSR 2026, arXiv 2602.20284) · "Auto-repair without test cases" (arXiv 2510.13575).
- *AI safety for log/CI agents:* LogJack (arXiv 2604.15368) · GitInject (arXiv 2606.09935) · "Agentic Workflow Injection in GitHub Actions" (arXiv 2605.07135) · Clinejection research note (CSA, Mar 2026).
- *Platform and IaC context:* "Platform engineering and internal developer portals: a multivocal literature review" (Frontiers, 2026) · DORA platform engineering findings · "Cloud-Native Computing: A Survey from the Perspective of Services" (arXiv 2306.14402) · IaCGen/DPIaC-Eval (arXiv 2506.05623), TerraFormer (arXiv 2601.08734).

## 11. FILE CONVENTIONS

`docs/BRIEF.md` (this file) · `docs/HANDOFF.md` (updated after every task; keep under 60 lines) · `docs/PROGRESS.md` (week-by-week checklist) · `docs/DECISIONS.md` · `docs/ARCHITECTURE.md` · `docs/SECURITY.md` · `docs/RESEARCH.md` · `benchmarks/` (hostile, injection, idle, autoscale, isolation, deploy-success) · `sample-apps/` · `backend/` · `frontend/` · `infra/` · `scripts/`.

## 12. FIRST RESPONSE IN WEEK 1

Do not code yet. Summarize your understanding in 10 lines, ask up to 7 questions with recommended answers (OS, laptop specs, whether `/dev/kvm` is available, domain, student status, preferred LLM provider, research focus), list tools to install with one-line explanations, and save this brief to `docs/BRIEF.md`.

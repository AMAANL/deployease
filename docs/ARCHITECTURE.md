# DeployEase — Architecture

This page explains how DeployEase fits together in plain language. Every new cloud term gets a one-line analogy.

## System diagram

```mermaid
flowchart TD
    User["User (Browser)"] --> Frontend["Frontend Dashboard\n(React + Vite + Tailwind)"]
    Frontend -- "REST + WebSocket" --> Backend["Backend API\n(FastAPI)"]
    Backend --> DB["PostgreSQL\n(Projects, Users, History)"]
    Backend --> Redis["Redis\n(Job Queue & Live Logs)"]
    Redis --> Worker["Background Worker\n(Builds & Deploys)"]
    Worker --> Builder["Sandboxed Builder\n(Buildpacks / Dockerfile fallback)"]
    Builder --> Registry["Local Registry\n(registry:2)"]
    Worker --> Runtime["RuntimeProvider\n(Docker L1 / k3s / gVisor)"]
    Visitor["App Visitor"] --> Proxy["Traefik + Activator Proxy\n(Routes & Wakes Sleeping Apps)"]
    Proxy --> Runtime
    Backend -. "optional" .-> LLM["LLMProvider\n(Tier 0 Rules -> Gemini / Ollama)"]
    Backend --> Storage["StorageProvider\n(Logs, Artifacts, SBOMs)"]
    Backend --> DNS["DnsProvider\n(localtest.me / Cloudflare)"]
```

*(Note: In Week 1 only **Frontend**, **Backend**, **PostgreSQL**, and **Redis** run inside `docker compose up`. The other boxes arrive in later weeks — see [ROADMAP.md](./ROADMAP.md).)*

## Components in plain language

| Component | Analogy | What it does |
|---|---|---|
| **Frontend Dashboard** | The restaurant menu and status board | Lets beginners paste a GitHub URL, view traffic-light health, read DeployBot explanations, and inspect logs. |
| **Backend API (FastAPI)** | The restaurant manager | Handles sign-up/login, saves projects, starts deploy jobs, and streams live logs. |
| **PostgreSQL** | The filing cabinet | Permanently stores users, projects, encrypted env vars, deployments, security scores, and audit logs. |
| **Redis** | The kitchen ticket rail | Holds queued build jobs and broadcasts live log lines (`pub/sub`) so the browser updates in real time. |
| **Background Worker** | The chef | Picks up build jobs from Redis so the web API never freezes while an app builds. |
| **Sandboxed Builder** | A locked test kitchen | Builds untrusted user code with no Docker socket, no host mounts, and strict time/size limits. Uses Dockerfile fallback on `arm64` if Buildpacks lacks support. |
| **Local Registry** | The pantry | Stores built container images locally so apps can start/restart quickly. |
| **Traefik + Activator Proxy** | The receptionist & snooze alarm | Gives each app its own URL (`app.localtest.me`), blocks idle probes from keeping apps awake, and wakes sleeping apps when a real visitor arrives. |
| **DeployBot** | A careful tutor | Reads build/runtime logs. Checks fast free rules (**Tier 0**) first; calls an optional AI (**Tier 1**) only when unsure, with read-only tools and strict JSON validation. |

## Provider interfaces (contracts only)

Defined in [backend/app/providers/interfaces.py](../backend/app/providers/interfaces.py). An **interface** is like a wall-socket shape: any free service that fits the plug can be swapped in without rewriting DeployEase.

1. **`RuntimeProvider`** — runs, pauses, wakes, stops, and reads logs from user apps.
   - Methods: `deploy(spec)`, `freeze(app_id)`, `wake(app_id)`, `stop(app_id)`, `status(app_id)`, `logs(app_id, tail)`
   - Planned adapters: Docker (L1 hardened on Mac/Linux), gVisor (`runsc`) / microVM on Linux VM (Week 19), k3s on demand (Week 16).
2. **`LLMProvider`** — optional AI backend for DeployBot Tier 1.
   - Methods: `complete_json(system_prompt, user_payload)`
   - Planned adapters: Google Gemini free tier (opt-in), Groq free tier, local Ollama (only on machines with enough RAM).
3. **`StorageProvider`** — stores build logs, uploaded ZIPs, and SBOM files.
   - Methods: `put(key, data)`, `get(key)`, `delete(key)`
   - Planned adapters: local filesystem (default in Compose), free S3-compatible bucket later if needed.
4. **`DnsProvider`** — assigns a live web address to each project.
   - Methods: `bind(subdomain, target)`, `unbind(subdomain)`
   - Planned adapters: `localtest.me` (local dev), Cloudflare Tunnel / student-pack domain (Week 18).

## Hardware & memory constraints (local Mac)

- **Machine:** Apple Silicon (`arm64`, M2), 8 GB RAM, 28 GB free disk, no `/dev/kvm`.
- **Base images:** Official multi-arch (`linux/arm64` + `linux/amd64`).
- **RAM budget:** Default `docker compose up` hard-caps containers at **~1.9 GB total** (`postgres` 512 MB, `redis` 128 MB, `backend` 512 MB, `frontend` 768 MB).
- **On-demand only:** k3s and Ollama stay outside default Compose.
- **L2/L3 isolation:** gVisor and microVM tests run on a Linux VM in Week 19, not on macOS.

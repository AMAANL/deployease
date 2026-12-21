# DeployEase — Architecture

This page explains how DeployEase fits together in plain language. Every new cloud term gets a one-line analogy.

## System diagram (Week 9A — Privilege-Separated Build & Run)

```mermaid
flowchart TD
    User["User (Browser)"] --> Frontend["Frontend Dashboard\n(React + Vite + Tailwind)"]
    Frontend -- "REST + Single-use WS Ticket" --> Backend["Backend API\n(FastAPI, NO docker.sock)"]
    Backend --> DB["PostgreSQL\n(Alembic migrations on boot)"]
    Backend --> Redis["Redis\n(Queue, Pub/Sub, WS Tickets)"]
    Redis --> Worker["Background Worker\n(NO docker.sock)"]
    subgraph BuildNet["build-net (internal)"]
      Worker -- "buildctl (TCP)" --> BuildKit["Rootless BuildKit\n(NO privileged, NO host mounts)"]
      BuildKit -- "push HTTP (internal only)" --> Registry["Local Registry\n(registry:2)"]
    end
    subgraph RuntimeNet["runtime-net (internal)"]
      Backend --> Agent["runtime-agent\n(ONLY holder of docker.sock)"]
      Worker --> Agent
    end
    Agent -- "pulls localhost:5001\nforces L1 hardening" --> App["User App Container\n(deployease-app-slug)"]
    subgraph ProxyNet["proxy-net + socket-proxy-net"]
      Proxy["Traefik v3.6\n(NO raw docker.sock)"] -- "read-only" --> SockProxy["docker-socket-proxy\n(list/inspect only)"]
      Proxy --> App
    end
    Visitor["App Visitor\n<slug>.localtest.me"] --> Proxy
```

## Trust boundaries (plain language)

1. **Backend & Worker never touch Docker directly:** Even if a bug or untrusted repo somehow exploits the worker, it has **no** `/var/run/docker.sock`.
2. **`buildkit` is fenced inside `build-net`:** It runs rootless with no host mounts and can only talk to the worker and the local `registry:2`.
3. **`runtime-agent` is the single gatekeeper:** It is the **only** DeployEase service with `/var/run/docker.sock`. It accepts only typed specs from `backend`/`worker` (authenticated via `RUNTIME_AGENT_SECRET`), rejects unknown fields, rejects non-local images, and **always** forces L1 hardening itself.
4. **Traefik gets a read-only peephole (`socket-proxy`):** Traefik can list and inspect containers to route `<slug>.localtest.me`, but cannot create, delete, or `exec` into containers.
5. **User apps are isolated:** Each app lives on its own `deployease-app-<slug>` bridge network plus `proxy-net` for HTTP ingress — it cannot reach Postgres, Redis, `buildkit`, or `runtime-agent`.

## Provider interfaces (contracts only)

Defined in [backend/app/providers/interfaces.py](../backend/app/providers/interfaces.py):
- **`RuntimeProvider`** — implemented by `RuntimeAgentClient` (calls `runtime-agent`).
- **`LLMProvider`** — planned for DeployBot Tier 1 (Gemini free tier opt-in, Groq, Ollama).
- **`StorageProvider`** — logs, uploaded ZIPs, SBOMs.
- **`DnsProvider`** — `localtest.me` locally; Cloudflare Tunnel / domain in Week 18.

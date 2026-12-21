# DeployEase — Security Design & Threat Model (v0)

*(Updated in Week 2. Expanded in Weeks 7–9 and 19.)*

## Plain-language Threat Model v0

A **threat model** is simply a checklist of: *what we protect, who might attack it, and how we stop them.*

### Assets (what we protect)
1. **User accounts & passwords** (`users` table).
2. **Sessions & tokens** (short-lived JWT access tokens + `HttpOnly` refresh cookies).
3. **Audit trail** (`audit_events` table showing who did what and when).
4. **Platform database & secrets** (never exposed to deployed user apps or AI).
5. **User project source code & env vars** (added Weeks 3–6).

### Attackers (who might try to break in)
1. **Anonymous internet bots** — guess passwords, spam signup, probe endpoints.
2. **Malicious registered user** — tries to reach admin pages, tamper with other users' projects, or run hostile code/SSRF URLs.
3. **Prompt injector (later)** — puts fake instructions inside app logs to trick DeployBot.

### Risks & Week 2 Mitigations

| Risk | How an attacker tries it | Our defense in Week 2 |
|---|---|---|
| **Stolen password database** | Leaks DB dump and cracks weak hashes | **Argon2** password hashing (memory-hard, salted) — plain passwords are never stored. |
| **Brute-force / credential stuffing** | Thousands of fast login guesses | Per-IP/email **rate limiting** (`429`) + **account lockout** after 5 wrong tries (`423`, 15 min). |
| **Session hijacking / stale logout** | Stealing or replaying an old token | Short-lived access tokens (15 min), `HttpOnly` + `SameSite=Lax` refresh cookies, **`token_version`** revocation on logout & role change. |
| **Privilege escalation** | Regular user calling admin routes | Server-side `require_admin` check (`403`) on every admin endpoint; role changes audited. |
| **SQL injection** | Typing `' OR '1'='1` into login | SQLAlchemy parameterized queries + strict Pydantic `EmailStr` validation. |
| **No visibility into attacks** | Silent failed logins / role changes | `audit_events` logs `signup`, `login_success`, `login_failed`, `account_locked`, `logout`, `role_change`. |
| **Email enumeration** | Checking which emails exist | Generic `"Invalid email or password."` error on login failures. |

## Container hardening (Week 6 — L1 Defaults)

Every deployed app container is started by `DockerRuntime` (`backend/app/providers/docker_runtime.py`) with these flags:

| Flag | Plain-language analogy | Attack it stops |
|---|---|---|
| `--user 10001:10001` | Giving a guest a regular key, not the master key | Stops code inside the container from running as `root`. |
| `--read-only` | Laminating the instruction manual | Stops attackers from rewriting app binaries or planting persistent malware on disk. |
| `--tmpfs /tmp:rw,noexec,nosuid,size=64m` | A tiny whiteboard that wipes clean on restart | Lets normal apps write temporary files while blocking attackers from executing scripts out of `/tmp` or filling the disk. |
| `--cap-drop ALL` | Removing every special tool from the toolbox | Blocks low-level kernel tricks (`NET_RAW`, `SYS_ADMIN`, `SYS_PTRACE`). |
| `--security-opt no-new-privileges:true` | Banning sneaky badge upgrades | Stops `setuid` binaries inside the container from gaining extra permissions. |
| Default **seccomp** profile | A bouncer with a strict list of allowed moves | Blocks dangerous Linux system calls without turning seccomp off (`unconfined` is never used). |
| `--memory` + equal `--memory-swap` | Putting a hard ceiling on how much RAM a table can hog | Stops memory-hog apps from crashing the host laptop (OOM-killed cleanly). |
| `--cpus` | Capping how many slices of CPU one app can take | Stops a single app from starving every other app or the dashboard. |
| `--pids-limit 64` | Limiting how many helpers one app can spawn | Stops **fork bombs** from freezing the machine. |
| `--network deployease-app-<slug>` | Giving each tenant their own locked apartment | Isolates app traffic from the platform database and other tenants. |
| No `docker.sock` / no host mounts | No spare keys to the building | Stops an app from controlling Docker or reading host files. |

### Hostile test #1 (fork bomb & memory hog)
Located at `benchmarks/hostile/fork-bomb-and-oom/`. Build and run inside the exact L1 limits to verify containment:
```bash
docker build -t deployease-hostile-1 benchmarks/hostile/fork-bomb-and-oom
docker run --rm --user 10001:10001 --read-only --cap-drop ALL --security-opt no-new-privileges:true --pids-limit 64 --memory 256m --memory-swap 256m deployease-hostile-1 python attack.py fork
docker run --rm --user 10001:10001 --read-only --cap-drop ALL --security-opt no-new-privileges:true --pids-limit 64 --memory 256m --memory-swap 256m deployease-hostile-1 python attack.py memory
```
Expected result: `fork` prints `[contained] fork blocked after ... children`, and `memory` is terminated by the kernel OOM killer (exit code `137`) without freezing your Mac.

## Privilege-Separated Build & Run (Week 9A)

### Trust boundaries
- **No `docker.sock` in `backend` or `worker`:** Both services talk to `runtime-agent` over internal `runtime-net` using a shared secret (`X-Agent-Secret`, constant-time `hmac.compare_digest`).
- **Narrow `runtime-agent` threat model:** Only accepts typed `DeploySpec` (`extra="forbid"`). Rejects non-local images, `..` traversal, privileged ports, absurd CPU/RAM, and unknown options (`privileged`, `volumes`, `network_mode`). Always forces L1 hardening itself.
- **Read-only `docker-socket-proxy` for Traefik:** Exposes only `CONTAINERS`, `NETWORKS`, `INFO`, and `EVENTS` (`POST=0`, `EXEC=0`, `VOLUMES=0`, `IMAGES=0`).
- **Single-use WS tickets & log scrubbing:** WebSocket logs use 30s single-use Redis tickets (`?ticket=`) instead of JWTs in query strings (`?token=` is rejected). `ScrubbingLogFilter` strips `Bearer`, query secrets, and `X-Agent-Secret` from logs.

### Relaxed BuildKit settings & residual risks (D12)
`buildkit` runs `moby/buildkit:v0.18.2-rootless` (NOT `privileged: true`, NO host mounts, isolated on `build-net`, capped at `1536m`). It uses the minimum required to run inside an unprivileged container:
- `seccomp:unconfined`
- `apparmor:unconfined`
- `--oci-worker-no-process-sandbox`

**Residual risk (what is NOT yet protected on macOS):**
- BuildKit shares the OrbStack Linux VM kernel — a kernel zero-day or malicious build script during `RUN` could attempt container escape inside that VM. Full L2 (gVisor) / L3 (microVM) builder isolation requires Linux `/dev/kvm` and will be evaluated in Week 19.
- Plain HTTP push to `registry:5000` is allowed **only** inside internal `build-net`.

## Planned Defense-in-Depth Layers (from BRIEF section 5)
1. Isolation ladder (L1 hardened container → L2 gVisor → L3 microVM on Linux VM in Week 19).
2. Sandboxed builds (no Docker socket, no host mounts, no registry creds).
3. Network isolation & SSRF/metadata blocking (`169.254.169.254`).
4. Supply chain scans (Trivy, Syft SBOM, gitleaks, cosign).
5. Secrets encryption & log redaction.
6. Abuse controls & audit log.
7. Plain-language Security Score (A–F).
8. Hostile-app benchmark suite (`benchmarks/hostile/`).

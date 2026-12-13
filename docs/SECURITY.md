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

## Planned Defense-in-Depth Layers (from BRIEF section 5)
1. Isolation ladder (L1 hardened container → L2 gVisor → L3 microVM on Linux VM in Week 19).
2. Sandboxed builds (no Docker socket, no host mounts, no registry creds).
3. Network isolation & SSRF/metadata blocking (`169.254.169.254`).
4. Supply chain scans (Trivy, Syft SBOM, gitleaks, cosign).
5. Secrets encryption & log redaction.
6. Abuse controls & audit log.
7. Plain-language Security Score (A–F).
8. Hostile-app benchmark suite (`benchmarks/hostile/`).

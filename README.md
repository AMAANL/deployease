# DeployEase

A beginner-friendly, security-first app hosting platform (PaaS): paste a GitHub URL, watch live build logs, get a live URL (`http://<slug>.localtest.me`), and understand your app with plain-language status and safe AI help.

- **Architecture & Trust Boundaries:** [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
- **Security Design & Residual Risks:** [docs/SECURITY.md](./docs/SECURITY.md)
- **24-Week Roadmap:** [docs/ROADMAP.md](./docs/ROADMAP.md)
- **Current Status / Handoff:** [docs/HANDOFF.md](./docs/HANDOFF.md)

## Quick start (fresh clone on Apple Silicon Mac)

1. Install & start [OrbStack](https://orbstack.dev/): `brew install --cask orbstack` and open it once.
2. Clone the repo and enter it:
   ```bash
   git clone https://github.com/AMAANL/deployease.git
   cd deployease
   ```
3. *(Optional)* Copy `.env.example` to `.env` if you want to customize secrets (`RUNTIME_AGENT_SECRET`, `ENCRYPTION_KEY`, `JWT_SECRET_KEY`). Never commit `.env`.
4. Start the full privilege-separated stack (runs Alembic migrations automatically; uses ~350 MiB idle RAM):
   ```bash
   docker compose up --build -d
   ```
5. Open in your browser:
   - **Dashboard:** http://localhost:5173
   - **API docs:** http://localhost:8000/docs
   - **Health check:** http://localhost:8000/health
6. Run the automated end-to-end smoke test (deploys all 5 sample apps, curls `http://<slug>.localtest.me`, and cleans up):
   ```bash
   bash scripts/smoke_test.sh
   ```

## Stop & reset

```bash
docker compose down        # keep database & registry data
docker compose down -v     # wipe local database & registry data (fresh reset)
```

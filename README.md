# DeployEase

A beginner-friendly, security-first app hosting platform (PaaS): paste a GitHub URL, watch live build logs, get a live URL, and understand your app with plain-language status and safe AI help.

- **Architecture:** [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
- **24-Week Roadmap:** [docs/ROADMAP.md](./docs/ROADMAP.md)
- **Project Brief:** [docs/BRIEF.md](./docs/BRIEF.md)
- **Current Status / Handoff:** [docs/HANDOFF.md](./docs/HANDOFF.md)

## Quick start (fresh clone)

1. Install Docker (on an 8 GB Mac, we recommend [OrbStack](https://orbstack.dev/): `brew install --cask orbstack` and open it once).
2. Clone and enter the repo:
   ```bash
   git clone https://github.com/AMAANL/deployease.git
   cd deployease
   ```
3. *(Optional)* Copy the example env file if you want to customize settings:
   ```bash
   cp .env.example .env
   ```
   Never commit `.env` (it is already in `.gitignore`).
4. Start the stack (Postgres, Redis, FastAPI backend, React frontend — all `arm64`-compatible, capped under ~1.9 GB RAM):
   ```bash
   docker compose up --build
   ```
5. Open in your browser:
   - **Frontend:** http://localhost:5173
   - **Backend hello:** http://localhost:8000
   - **Health check:** http://localhost:8000/health
   - **Interactive API docs:** http://localhost:8000/docs

## Running checks without Docker

- **Backend lint:** `cd backend && ruff check .`
- **Backend tests:** `cd backend && pip install -r requirements-dev.txt && pytest -q`
- **Frontend tests & build:** `cd frontend && npm install && npm run lint && npm test && npm run build`
- **Secret scan:** `gitleaks detect --source .` (also runs automatically in GitHub Actions)

## Stop the stack

```bash
docker compose down
```

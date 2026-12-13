"""Seed local demo user, quota, and sample projects (idempotent).

Usage (from backend/ or inside the backend container):
    python ../scripts/seed.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.models import Project, Quota, User  # noqa: E402
from app.security import hash_password  # noqa: E402

DEMO_EMAIL = os.getenv("SEED_DEMO_EMAIL", "demo@deployease.local")
DEMO_PASSWORD = os.getenv("SEED_DEMO_PASSWORD", "DemoPass123!")

DEMO_PROJECTS = [
    {
        "name": "Portfolio Site",
        "slug": "portfolio-site",
        "repo_url": "https://github.com/AMAANL/deployease",
        "branch": "main",
        "sleep_policy": "smart",
        "isolation_level": "strongest-available",
    },
    {
        "name": "Study Notes API",
        "slug": "study-notes-api",
        "repo_url": "https://github.com/tiangolo/fastapi",
        "branch": "master",
        "sleep_policy": "sleep-15m",
        "isolation_level": "strongest-available",
    },
]


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user is None:
            user = User(
                email=DEMO_EMAIL,
                password_hash=hash_password(DEMO_PASSWORD),
                role="user",
            )
            db.add(user)
            db.flush()
            print(f"Created demo user: {DEMO_EMAIL}")
        else:
            print(f"Demo user already exists: {DEMO_EMAIL}")

        quota = db.scalar(select(Quota).where(Quota.user_id == user.id))
        if quota is None:
            db.add(Quota(user_id=user.id, max_projects=3))

        for item in DEMO_PROJECTS:
            existing = db.scalar(
                select(Project).where(
                    Project.owner_id == user.id,
                    Project.slug == item["slug"],
                )
            )
            if existing is None:
                db.add(Project(owner_id=user.id, status="not_deployed", **item))
                print(f"Created demo project: {item['name']}")

        db.commit()
    print("Seed complete.")


if __name__ == "__main__":
    seed()

import os
import secrets

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./deployease.db")
APP_ENV = os.getenv("APP_ENV", "development")

# Generate a fresh ephemeral secret if none is provided (no hardcoded secrets in git).
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(48)
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

REFRESH_COOKIE_NAME = "deployease_refresh"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

MAX_FAILED_LOGINS = int(os.getenv("MAX_FAILED_LOGINS", "5"))
LOCKOUT_MINUTES = int(os.getenv("LOCKOUT_MINUTES", "15"))

RATE_LIMIT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "10"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
LOCAL_REGISTRY = os.getenv("LOCAL_REGISTRY", "registry:5000")
BUILDKIT_HOST = os.getenv("BUILDKIT_HOST", "tcp://buildkit:1234")
BUILD_TIMEOUT_SECONDS = int(os.getenv("BUILD_TIMEOUT_SECONDS", "300"))
BUILD_MAX_LOG_BYTES = int(os.getenv("BUILD_MAX_LOG_BYTES", str(256 * 1024)))
BUILD_MAX_CONTEXT_MB = int(os.getenv("BUILD_MAX_CONTEXT_MB", "100"))
BUILD_MAX_IMAGE_MB = int(os.getenv("BUILD_MAX_IMAGE_MB", "1024"))
BUILD_QUEUE_KEY = "deployease:build_queue"
LOG_CHANNEL_PREFIX = "deployease:logs:"

RUNTIME_AGENT_URL = os.getenv("RUNTIME_AGENT_URL", "http://runtime-agent:8081")
RUNTIME_AGENT_SECRET = os.getenv("RUNTIME_AGENT_SECRET", "")

# Optional Fernet key for encrypting env vars at rest (auto-generated if unset locally).
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY") or ""
MAX_CRASH_RESTARTS = int(os.getenv("MAX_CRASH_RESTARTS", "3"))
RESTART_BACKOFF_SECONDS = (2, 5, 15)

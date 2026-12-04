import os
import secrets
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def signing_secret() -> str:
    configured = os.getenv("JWT_SECRET_KEY")
    if configured:
        if len(configured.encode()) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 bytes")
        return configured
    path = ROOT / ".jwt-secret"
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return path.read_text().strip()
    with os.fdopen(descriptor, "w") as secret_file:
        secret = secrets.token_urlsafe(48)
        secret_file.write(secret)
    return secret


JWT_SECRET_KEY = signing_secret()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30
CORS_ORIGINS = [origin.strip() for origin in os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if origin.strip()]
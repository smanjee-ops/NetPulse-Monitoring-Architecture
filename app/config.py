import os
import secrets
import tempfile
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
    if not path.exists():
        descriptor, temporary_path = tempfile.mkstemp(prefix=".jwt-secret-", dir=ROOT)
        try:
            with os.fdopen(descriptor, "w") as secret_file:
                secret_file.write(secrets.token_urlsafe(48))
            try:
                os.link(temporary_path, path)
            except FileExistsError:
                pass
        finally:
            os.unlink(temporary_path)
    secret = path.read_text().strip()
    if len(secret.encode()) < 32:
        raise ValueError("Local signing secret must be at least 32 bytes")
    return secret


JWT_SECRET_KEY = signing_secret()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30
CORS_ORIGINS = [origin.strip() for origin in os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if origin.strip()]
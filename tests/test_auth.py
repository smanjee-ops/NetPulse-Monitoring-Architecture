import os
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app import config
from app.db.database import create_database_engine
from app.db.models import Base, UserRow
from app.main import create_app
from app.security import hash_password, verify_password
from scripts.seed_users import seed_users


def test_local_signing_secret_creation_and_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    generated = config.signing_secret()
    assert len(generated.encode()) >= 32
    assert config.signing_secret() == generated
    assert (tmp_path / ".jwt-secret").stat().st_mode & 0o077 == 0
    (tmp_path / ".jwt-secret").write_text("")
    with pytest.raises(ValueError, match="signing secret"):
        config.signing_secret()


def test_concurrent_signing_secret_creation(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with ThreadPoolExecutor(max_workers=8) as executor:
        secrets = list(executor.map(lambda _: config.signing_secret(), range(16)))
    assert len(set(secrets)) == 1
    assert len(secrets[0].encode()) >= 32
    assert not list(tmp_path.glob(".jwt-secret-*"))


def test_login_and_permissions(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'auth.db'}")
    app = create_app(engine)
    with TestClient(app) as client:
        with app.state.session_factory() as session:
            session.add_all([UserRow(username="admin", hashed_password=hash_password("admin-password"), role="admin"), UserRow(username="viewer", hashed_password=hash_password("viewer-password"), role="viewer")])
            session.commit()
        assert client.get("/health").status_code == 200
        assert client.get("/devices").status_code == 401
        assert client.post("/auth/login", json={"username": "missing", "password": "wrong"}).status_code == 401
        admin = client.post("/auth/login", json={"username": "admin", "password": "admin-password"}).json()["access_token"]
        viewer = client.post("/auth/login", json={"username": "viewer", "password": "viewer-password"}).json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin}"}
        viewer_headers = {"Authorization": f"Bearer {viewer}"}
        assert client.get("/auth/me", headers=viewer_headers).json() == {"username": "viewer", "role": "viewer", "is_active": True}
        device = {"device_id": "R1", "name": "Router", "device_type": "router", "ip_address": "10.0.0.1", "status": "online"}
        assert client.post("/devices", json=device, headers=viewer_headers).status_code == 403
        assert client.post("/devices", json=device, headers=admin_headers).status_code == 201
        assert client.get("/devices", headers=viewer_headers).status_code == 200
        assert client.patch("/devices/R1/status", json={"status": "offline"}, headers=viewer_headers).status_code == 403
        assert client.patch("/devices/R1/status", json={"status": "offline"}, headers=admin_headers).status_code == 200
    engine.dispose()


@pytest.fixture
def auth_client(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'security.db'}")
    app = create_app(engine)
    with TestClient(app) as client:
        with app.state.session_factory() as session:
            session.add_all([
                UserRow(username="admin", hashed_password=hash_password("correct-admin-password"), role="admin"),
                UserRow(username="viewer", hashed_password=hash_password("correct-viewer-password"), role="viewer"),
                UserRow(username="inactive", hashed_password=hash_password("correct-inactive-password"), role="viewer", is_active=False),
                UserRow(username="malformed", hashed_password="$argon2id$v=19$m=65536,t=3,p=4$broken", role="viewer"),
            ])
            session.commit()
        yield client, app
    engine.dispose()


def test_invalid_credentials_and_hashes(auth_client, capsys):
    client, _ = auth_client
    for username, password in [("admin", "wrong-password"), ("unknown", "wrong-password"), ("inactive", "correct-inactive-password"), ("malformed", "wrong-password")]:
        response = client.post("/auth/login", json={"username": username, "password": password})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json() == {"detail": "Invalid credentials"}
    response = client.post("/auth/login", json={"username": "admin", "password": "secret-marker" * 200})
    assert response.status_code == 422
    assert "secret-marker" not in response.text
    assert "secret-marker" not in capsys.readouterr().err
    assert not verify_password("anything", "not-a-hash")


def test_tokens_and_live_user_permissions(auth_client):
    client, app = auth_client
    token = client.post("/auth/login", json={"username": "viewer", "password": "correct-viewer-password"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    for path in ("/devices", "/devices/summary", "/alerts", "/analytics/devices", "/auth/me"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer invalid"}).status_code == 401
        assert client.get(path, headers=headers).status_code == 200
    assert client.get("/devices/missing").status_code == 401
    assert client.get("/devices/missing/probe").status_code == 401
    now = datetime.now(timezone.utc)
    expired = jwt.encode({"sub": "1", "iat": now - timedelta(minutes=60), "exp": now - timedelta(minutes=30)}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    missing_claim = jwt.encode({"sub": "1", "exp": now + timedelta(minutes=5)}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    huge_subject = jwt.encode({"sub": "9" * 100, "iat": now, "exp": now + timedelta(minutes=5)}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    tampered = token.rsplit('.', 1)[0] + '.invalid'
    for invalid in (expired, missing_claim, huge_subject, tampered):
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {invalid}"}).status_code == 401
    with app.state.session_factory() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "viewer"))
        user.role = "admin"
        session.commit()
    assert client.get("/auth/me", headers=headers).json()["role"] == "admin"
    with app.state.session_factory() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "viewer"))
        user.is_active = False
        session.commit()
    assert client.get("/auth/me", headers=headers).status_code == 401
    with app.state.session_factory() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "viewer"))
        session.delete(user)
        session.commit()
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_headers_cors_and_validation(auth_client):
    client, _ = auth_client
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options("/devices", headers={"Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
    response = client.options("/devices", headers={"Origin": "https://untrusted.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in response.headers
    token = client.post("/auth/login", json={"username": "admin", "password": "correct-admin-password"}).json()["access_token"]
    response = client.post("/devices", headers={"Authorization": f"Bearer {token}"}, json={"device_id": " ", "name": "x", "device_type": "router", "ip_address": "10.0.0.1"})
    assert response.status_code == 422


def test_seed_idempotency_and_password_requirements(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'seed.db'}")
    Base.metadata.create_all(engine)
    from sqlalchemy.orm import Session
    with Session(engine) as session:
        with pytest.raises(ValueError):
            seed_users(session, "short", "another-password")
        assert seed_users(session, "admin-password-123", "viewer-password-123") == (2, 0)
        assert seed_users(session, "changed-admin-password", "changed-viewer-password") == (0, 2)
        users = session.scalars(select(UserRow).order_by(UserRow.username)).all()
        assert [(user.username, user.role, user.is_active) for user in users] == [("admin", "admin", True), ("viewer", "viewer", True)]
        assert verify_password("admin-password-123", users[0].hashed_password)
        assert not verify_password("changed-admin-password", users[0].hashed_password)
    engine.dispose()


def test_seed_command_is_idempotent_without_logging_passwords(tmp_path):
    project_root = Path(__file__).resolve().parent.parent
    environment = os.environ.copy()
    environment.update({
        "PYTHONPATH": str(project_root),
        "JWT_SECRET_KEY": secrets.token_urlsafe(48),
        "DEMO_ADMIN_PASSWORD": "isolated-admin-password",
        "DEMO_VIEWER_PASSWORD": "isolated-viewer-password",
    })
    outputs = []
    for _ in range(2):
        result = subprocess.run(
            [sys.executable, "-m", "scripts.seed_users"], cwd=tmp_path,
            env=environment, capture_output=True, text=True, check=True,
        )
        outputs.append(result.stdout)
        assert "isolated-admin-password" not in result.stdout + result.stderr
        assert "isolated-viewer-password" not in result.stdout + result.stderr
    assert "2 inserted, 0 already present" in outputs[0]
    assert "0 inserted, 2 already present" in outputs[1]
    engine = create_database_engine(f"sqlite:///{tmp_path / 'netpulse.db'}")
    from sqlalchemy.orm import Session
    with Session(engine) as session:
        users = session.scalars(select(UserRow).order_by(UserRow.username)).all()
        assert [(user.username, user.role, user.is_active) for user in users] == [("admin", "admin", True), ("viewer", "viewer", True)]
    engine.dispose()
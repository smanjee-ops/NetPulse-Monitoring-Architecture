import pytest
from fastapi.testclient import TestClient

from app.db.database import create_database_engine
from app.main import create_app


@pytest.fixture
def client(tmp_path) -> TestClient:
    engine = create_database_engine(f"sqlite:///{tmp_path / 'api.db'}")
    with TestClient(create_app(engine)) as test_client:
        yield test_client
    engine.dispose()


@pytest.fixture
def device() -> dict[str, str]:
    return {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }


def test_endpoints_and_transition(client: TestClient, device: dict[str, str]) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/devices").json() == []
    response = client.post("/devices", json=device)
    assert response.status_code == 201
    assert response.json() == device
    assert client.get("/devices").json() == [device]
    assert client.get("/devices/RTR-101").json() == device
    assert client.post("/devices", json=device).status_code == 409
    for _ in range(2):
        response = client.patch("/devices/RTR-101/status", json={"status": "offline"})
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == "RTR-101"
    assert client.get("/devices/missing").status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404


@pytest.mark.parametrize(
    ("field", "value"),
    [("ip_address", "::1"), ("ip_address", "192.168.1.999"),
     ("device_type", "firewall"), ("status", "unknown")],
)
def test_invalid_device_returns_422(
    client: TestClient, device: dict[str, str], field: str, value: str
) -> None:
    device[field] = value
    assert client.post("/devices", json=device).status_code == 422


def test_openapi_contract_and_fresh_application(client: TestClient, tmp_path) -> None:
    schema = client.get("/openapi.json").json()
    assert sum(len(operations) for operations in schema["paths"].values()) == 8
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]
    assert "/devices/summary" in schema["paths"]
    assert "/devices/{device_id}/probe" in schema["paths"]
    assert client.get("/docs").status_code == 200
    engine = create_database_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    with TestClient(create_app(engine)) as fresh_client:
        assert fresh_client.get("/alerts").json() == []
    engine.dispose()


def test_summary_and_probe_do_not_mutate_device_or_alerts(
    client: TestClient, device: dict[str, str]
) -> None:
    assert client.get("/devices/summary").json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }
    client.post("/devices", json=device)
    client.post(
        "/devices",
        json={
            "device_id": "SW-102",
            "name": "Floor Switch",
            "device_type": "switch",
            "ip_address": "192.168.10.2",
            "status": "online",
        },
    )
    summary = client.get("/devices/summary").json()
    assert summary == {
        "total_devices": 2,
        "online_count": 2,
        "offline_count": 0,
        "device_types": ["router", "switch"],
    }
    client.patch("/devices/RTR-101/status", json={"status": "offline"})
    probe = client.get("/devices/RTR-101/probe")
    assert probe.status_code == 200
    assert probe.json() == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
    assert client.get("/devices/RTR-101").json()["status"] == "offline"
    assert len(client.get("/alerts").json()) == 1
    assert client.get("/devices/missing/probe").status_code == 404
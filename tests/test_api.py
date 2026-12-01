import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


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


def test_openapi_contract_and_fresh_application(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    assert sum(len(operations) for operations in schema["paths"].values()) == 6
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]
    assert client.get("/docs").status_code == 200
    assert TestClient(create_app()).get("/alerts").json() == []
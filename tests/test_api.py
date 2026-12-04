import json
import re
from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.db.database import create_database_engine
from app.auth import get_current_user
from app.dependencies import get_device_service
from app.logging_config import configure_logging
from app.main import create_app


@pytest.fixture
def client(tmp_path) -> TestClient:
    engine = create_database_engine(f"sqlite:///{tmp_path / 'api.db'}")
    app = create_app(engine)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="admin")
    with TestClient(app) as test_client:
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


def _json_events(output: str) -> list[dict[str, object]]:
    return [json.loads(line) for line in output.splitlines() if line.startswith("{")]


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
    assert sum(len(operations) for operations in schema["paths"].values()) == 11
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]
    assert "/devices/summary" in schema["paths"]
    assert "/devices/{device_id}/probe" in schema["paths"]
    assert client.get("/docs").status_code == 200
    engine = create_database_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    fresh_app = create_app(engine)
    fresh_app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="admin")
    with TestClient(fresh_app) as fresh_client:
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


def test_device_list_filters_search_and_pagination(client: TestClient) -> None:
    for index in reversed(range(22)):
        response = client.post(
            "/devices",
            json={
                "device_id": f"DEV-{index:02}",
                "name": "Cisco Core" if index == 3 else f"Device {index:02}",
                "device_type": "router" if index % 2 == 0 else "switch",
                "ip_address": f"10.60.0.{index + 1}",
                "status": "online" if index % 2 == 0 else "offline",
            },
        )
        assert response.status_code == 201

    all_devices = client.get("/devices").json()
    assert len(all_devices) == 22
    assert [device["device_id"] for device in all_devices] == [
        f"DEV-{index:02}" for index in range(22)
    ]
    assert [device["device_id"] for device in client.get("/devices?status=offline").json()] == [
        f"DEV-{index:02}" for index in range(1, 22, 2)
    ]
    assert [device["device_id"] for device in client.get("/devices?device_type=router").json()] == [
        f"DEV-{index:02}" for index in range(0, 22, 2)
    ]
    assert [device["device_id"] for device in client.get("/devices?search=cIsCo").json()] == [
        "DEV-03"
    ]
    assert [
        device["device_id"]
        for device in client.get(
            "/devices?search=Cisco&status=offline&device_type=switch"
        ).json()
    ] == ["DEV-03"]
    assert client.get("/devices?search=NoSuchDevice").json() == []
    assert [
        device["device_id"]
        for device in client.get("/devices?limit=5&offset=5").json()
    ] == [f"DEV-{index:02}" for index in range(5, 10)]
    offset_page = client.get("/devices?offset=2").json()
    assert len(offset_page) == 20
    assert [device["device_id"] for device in offset_page] == [
        f"DEV-{index:02}" for index in range(2, 22)
    ]


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_device_list_rejects_invalid_pagination(client: TestClient, query: str) -> None:
    assert client.get(f"/devices?{query}").status_code == 422


def test_request_ids_are_generated_validated_and_logged(
    client: TestClient, capsys
) -> None:
    generated = client.get("/health")
    generated_id = generated.headers["X-Request-ID"]
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", generated_id)
    generated_events = _json_events(capsys.readouterr().err)
    completion = next(event for event in generated_events if event["event"] == "request_completed")
    assert completion["request_id"] == generated_id
    assert completion["level"] == "info"
    assert completion["path"] == "/health"
    assert completion["status_code"] == 200
    datetime.fromisoformat(str(completion["timestamp"]).replace("Z", "+00:00"))

    supplied_id = "lab-trace-501"
    supplied = client.get("/health", headers={"X-Request-ID": supplied_id})
    assert supplied.headers["X-Request-ID"] == supplied_id
    supplied_events = _json_events(capsys.readouterr().err)
    assert any(
        event["event"] == "request_completed"
        and event["request_id"] == supplied_id
        for event in supplied_events
    )

    invalid = client.get("/health", headers={"X-Request-ID": "invalid/request"})
    invalid_id = invalid.headers["X-Request-ID"]
    assert invalid_id != "invalid/request"
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", invalid_id)
    invalid_events = _json_events(capsys.readouterr().err)
    assert any(
        event["event"] == "request_completed" and event["request_id"] == invalid_id
        for event in invalid_events
    )


def test_workflow_events_share_request_id_and_alert_is_not_duplicated(
    client: TestClient, device: dict[str, str], capsys
) -> None:
    request_id = "lab-trace-502"
    registered = client.post(
        "/devices", json=device, headers={"X-Request-ID": request_id}
    )
    assert registered.status_code == 201
    registration_events = _json_events(capsys.readouterr().err)
    assert {
        event["event"]
        for event in registration_events
        if event.get("request_id") == request_id
    } >= {"device_registration_requested", "device_registered", "request_completed"}

    response = client.patch(
        "/devices/RTR-101/status",
        json={"status": "offline"},
        headers={"X-Request-ID": request_id},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id
    status_events = _json_events(capsys.readouterr().err)
    correlated = [event for event in status_events if event.get("request_id") == request_id]
    assert {event["event"] for event in correlated} >= {
        "device_status_changed",
        "offline_alert_created",
        "request_completed",
    }

    repeated = client.patch(
        "/devices/RTR-101/status",
        json={"status": "offline"},
        headers={"X-Request-ID": request_id},
    )
    assert repeated.status_code == 200
    assert len(client.get("/alerts").json()) == 1


def test_domain_error_logs_one_safe_warning_and_completion(
    client: TestClient, device: dict[str, str], capsys
) -> None:
    response = client.get(
        "/devices/unknown-404", headers={"X-Request-ID": "lab-trace-503"}
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "Device unknown-404 not found"}
    events = _json_events(capsys.readouterr().err)
    warning_events = [event for event in events if event["level"] == "warning"]
    assert len(warning_events) == 1
    assert warning_events[0]["event"] == "device_not_found"
    assert warning_events[0]["error_type"] == "DeviceNotFoundError"
    assert warning_events[0]["device_id"] == "unknown-404"
    completion = next(event for event in events if event["event"] == "request_completed")
    assert completion["request_id"] == "lab-trace-503"
    assert completion["status_code"] == 404

    assert client.post("/devices", json=device).status_code == 201
    capsys.readouterr()
    duplicate = client.post("/devices", json=device)
    assert duplicate.status_code == 409
    conflict_events = _json_events(capsys.readouterr().err)
    conflict_warnings = [event for event in conflict_events if event["level"] == "warning"]
    assert len(conflict_warnings) == 1
    assert conflict_warnings[0]["event"] == "device_already_exists"
    assert conflict_warnings[0]["device_id"] == device["device_id"]


def test_unexpected_error_is_logged_safely_and_response_keeps_request_id(
    tmp_path, capsys
) -> None:
    class BrokenService:
        def get(self, device_id: str):
            raise ValueError("SENSITIVE-RAW-EXCEPTION")

    engine = create_database_engine(f"sqlite:///{tmp_path / 'unexpected.db'}")
    application = create_app(engine)
    application.dependency_overrides[get_device_service] = lambda: BrokenService()
    application.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="admin")
    try:
        with TestClient(application, raise_server_exceptions=False) as test_client:
            response = test_client.get(
                "/devices/RTR-TEST", headers={"X-Request-ID": "lab-trace-504"}
            )
        assert response.status_code == 500
        assert response.headers["X-Request-ID"] == "lab-trace-504"
        events = _json_events(capsys.readouterr().err)
        failed = next(event for event in events if event["event"] == "request_failed")
        assert failed["error_type"] == "ValueError"
        assert "SENSITIVE-RAW-EXCEPTION" not in str(failed)
        completed = [event for event in events if event["event"] == "request_completed"]
        assert len(completed) == 1
        assert completed[0]["status_code"] == 500
    finally:
        application.dependency_overrides.clear()
        engine.dispose()


def test_sensitive_log_fields_are_masked_in_json_output(capsys) -> None:
    configure_logging()
    import structlog

    structlog.get_logger("netpulse.redaction_test").info(
        "redaction_demo",
        token="DEMO-DO-NOT-USE",
        API_KEY="DEMO-KEY-DO-NOT-USE",
        device_id="RTR-TEST",
    )
    events = _json_events(capsys.readouterr().err)
    event = next(item for item in events if item["event"] == "redaction_demo")
    assert event["token"] == "***"
    assert event["API_KEY"] == "***"
    assert event["device_id"] == "RTR-TEST"
    assert "DEMO-DO-NOT-USE" not in str(events)
    assert "DEMO-KEY-DO-NOT-USE" not in str(events)
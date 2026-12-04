from datetime import datetime
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.db.database import create_database_engine
from app.db.models import AlertRow
from app.auth import get_current_user
from app.main import create_app


def test_analytics_empty_and_populated(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'analytics.db'}")
    app = create_app(engine)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="admin")
    with TestClient(app) as client:
        empty = client.get("/analytics/devices")
        assert empty.status_code == 200
        assert empty.json() == {"total_devices": 0, "online_count": 0, "offline_count": 0, "by_type": [], "total_alerts": 0, "alerts_per_device": [], "repeated_alert_devices": [], "latest_alerts": []}
        for device_id, device_type, status in [("R1", "router", "offline"), ("R2", "router", "online"), ("S1", "switch", "online")]:
            assert client.post("/devices", json={"device_id": device_id, "name": device_id, "device_type": device_type, "ip_address": "10.0.0.1", "status": status}).status_code == 201
        with app.state.session_factory() as session:
            session.add_all([
                AlertRow(device_id="R1", message="older", timestamp=datetime(2024, 1, 1)),
                AlertRow(device_id="R1", message="newer", timestamp=datetime(2024, 1, 2)),
                AlertRow(device_id="S1", message="switch", timestamp=datetime(2024, 1, 3)),
            ])
            session.commit()
        before = client.get("/devices").json(), client.get("/alerts").json()
        response = client.get("/analytics/devices", headers={"X-Request-ID": "analytics-test"})
        assert response.headers["X-Request-ID"] == "analytics-test"
        data = response.json()
        assert (data["total_devices"], data["online_count"], data["offline_count"], data["total_alerts"]) == (3, 2, 1, 3)
        assert data["by_type"] == [{"device_type": "router", "online": 1, "offline": 1}, {"device_type": "switch", "online": 1, "offline": 0}]
        assert [row["alert_count"] for row in data["alerts_per_device"]] == [2, 0, 1]
        assert data["repeated_alert_devices"] == [{"device_id": "R1", "name": "R1", "alert_count": 2}]
        assert [row["message"] for row in data["latest_alerts"]] == ["switch", "newer"]
        assert before == (client.get("/devices").json(), client.get("/alerts").json())
    engine.dispose()


def test_latest_alert_tie_and_orphan_counts(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'ties.db'}")
    app = create_app(engine)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="admin")
    with TestClient(app) as client:
        client.post("/devices", json={"device_id": "R1", "name": "Router", "device_type": "router", "ip_address": "10.0.0.1", "status": "online"})
        with app.state.session_factory() as session:
            session.add_all([
                AlertRow(device_id="R1", message="first", timestamp=datetime(2024, 1, 1)),
                AlertRow(device_id="R1", message="second", timestamp=datetime(2024, 1, 1)),
                AlertRow(device_id="missing", message="orphan", timestamp=datetime(2024, 1, 2)),
            ])
            session.commit()
        analytics = client.get("/analytics/devices").json()
        assert analytics["total_alerts"] == 3
        assert analytics["alerts_per_device"][0]["alert_count"] == 2
        assert [alert["message"] for alert in analytics["latest_alerts"]] == ["second"]
    engine.dispose()
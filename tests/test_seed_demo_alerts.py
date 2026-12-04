from datetime import datetime

import pytest
from sqlalchemy import select

from app.db.database import create_database_engine, create_session_factory
from app.db.models import AlertRow, Base, DeviceRow
from app.repositories.analytics_repository import AnalyticsRepository
from scripts.seed_demo_alerts import cleanup_demo_alerts, seed_demo_alerts


def test_demo_seed_is_repeatable_and_cleanup_preserves_data(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'demo.db'}")
    Base.metadata.create_all(engine)
    with create_session_factory(engine)() as session:
        session.add_all([DeviceRow(device_id=device_id, name=device_id, device_type="router", ip_address="10.0.0.1", status="offline") for device_id in ("A", "B", "C")])
        session.add(AlertRow(device_id="A", message="existing alert", timestamp=datetime(2020, 1, 1)))
        session.commit()
        assert seed_demo_alerts(session) == (4, 0)
        assert seed_demo_alerts(session) == (0, 4)
        analytics = AnalyticsRepository(session).devices()
        assert analytics.total_alerts == 5
        assert [(row.device_id, row.alert_count) for row in analytics.repeated_alert_devices] == [("A", 3)]
        assert len(analytics.latest_alerts) == 3
        assert cleanup_demo_alerts(session) == 4
        assert cleanup_demo_alerts(session) == 0
        assert session.scalars(select(AlertRow.message)).all() == ["existing alert"]
        assert len(session.scalars(select(DeviceRow)).all()) == 3
    engine.dispose()


def test_demo_seed_requires_existing_device(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    Base.metadata.create_all(engine)
    with create_session_factory(engine)() as session:
        with pytest.raises(ValueError, match="existing device"):
            seed_demo_alerts(session)
        assert session.scalars(select(AlertRow)).all() == []
    engine.dispose()
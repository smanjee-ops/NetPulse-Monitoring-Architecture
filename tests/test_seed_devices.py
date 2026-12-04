from sqlalchemy import select

from app.db.database import create_database_engine, create_session_factory
from app.db.models import Base, DeviceRow
from scripts.seed_devices import seed_devices


def test_seed_is_idempotent_and_preserves_existing_records(tmp_path) -> None:
    engine = create_database_engine(f"sqlite:///{tmp_path / 'seed.db'}")
    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        original = DeviceRow(
            device_id="UUID-original-device",
            name="Existing Original",
            device_type="router",
            ip_address="192.168.1.90",
            status="online",
        )
        matching_demo = DeviceRow(
            device_id="UUID-existing-demo",
            name="Cisco-Core-Router-01",
            device_type="router",
            ip_address="192.168.60.99",
            status="offline",
        )
        session.add_all([original, matching_demo])
        session.commit()

        inserted, skipped = seed_devices(session)
        assert (inserted, skipped) == (14, 1)

        inserted_again, skipped_again = seed_devices(session)
        assert (inserted_again, skipped_again) == (0, 15)

        devices = session.scalars(select(DeviceRow).order_by(DeviceRow.device_id)).all()
        assert len(devices) == 16
        assert session.get(DeviceRow, "UUID-original-device").name == "Existing Original"
        preserved_demo = session.get(DeviceRow, "UUID-existing-demo")
        assert preserved_demo.name == "Cisco-Core-Router-01"
        assert preserved_demo.ip_address == "192.168.60.99"
        assert preserved_demo.status == "offline"
    engine.dispose()
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.database import create_session_factory, engine
from app.db.models import Base, DeviceRow
from app.models import DeviceCreate


SEED_DEVICES = (
    {
        "device_id": "DEMO-ROUTER-01",
        "name": "Cisco-Core-Router-01",
        "device_type": "router",
        "ip_address": "192.168.60.11",
        "status": "online",
    },
    {
        "device_id": "DEMO-ROUTER-02",
        "name": "Branch-Router-02",
        "device_type": "router",
        "ip_address": "192.168.60.12",
        "status": "offline",
    },
    {
        "device_id": "DEMO-ROUTER-03",
        "name": "Office-Router-03",
        "device_type": "router",
        "ip_address": "192.168.60.13",
        "status": "online",
    },
    {
        "device_id": "DEMO-ROUTER-04",
        "name": "Edge-Router-04",
        "device_type": "router",
        "ip_address": "192.168.60.14",
        "status": "online",
    },
    {
        "device_id": "DEMO-ROUTER-05",
        "name": "Lab-Router-05",
        "device_type": "router",
        "ip_address": "192.168.60.15",
        "status": "offline",
    },
    {
        "device_id": "DEMO-SWITCH-01",
        "name": "Cisco-Edge-Switch-01",
        "device_type": "switch",
        "ip_address": "10.20.60.21",
        "status": "online",
    },
    {
        "device_id": "DEMO-SWITCH-02",
        "name": "Floor-Switch-02",
        "device_type": "switch",
        "ip_address": "10.20.60.22",
        "status": "online",
    },
    {
        "device_id": "DEMO-SWITCH-03",
        "name": "Branch-Switch-03",
        "device_type": "switch",
        "ip_address": "10.20.60.23",
        "status": "offline",
    },
    {
        "device_id": "DEMO-SWITCH-04",
        "name": "Lab-Switch-04",
        "device_type": "switch",
        "ip_address": "10.20.60.24",
        "status": "online",
    },
    {
        "device_id": "DEMO-SWITCH-05",
        "name": "Access-Switch-05",
        "device_type": "switch",
        "ip_address": "10.20.60.25",
        "status": "online",
    },
    {
        "device_id": "DEMO-SERVER-01",
        "name": "App-Server-01",
        "device_type": "server",
        "ip_address": "172.16.60.31",
        "status": "online",
    },
    {
        "device_id": "DEMO-SERVER-02",
        "name": "Database-Server-02",
        "device_type": "server",
        "ip_address": "172.16.60.32",
        "status": "online",
    },
    {
        "device_id": "DEMO-SERVER-03",
        "name": "Backup-Server-03",
        "device_type": "server",
        "ip_address": "172.16.60.33",
        "status": "offline",
    },
    {
        "device_id": "DEMO-SERVER-04",
        "name": "File-Server-04",
        "device_type": "server",
        "ip_address": "172.16.60.34",
        "status": "online",
    },
    {
        "device_id": "DEMO-SERVER-05",
        "name": "Monitoring-Server-05",
        "device_type": "server",
        "ip_address": "172.16.60.35",
        "status": "online",
    },
)


def seed_devices(session: Session) -> tuple[int, int]:
    inserted = 0
    skipped = 0
    try:
        for values in SEED_DEVICES:
            device = DeviceCreate(**values)
            existing = session.scalar(
                select(DeviceRow.device_id).where(
                    or_(
                        DeviceRow.device_id == device.device_id,
                        DeviceRow.name == device.name,
                        DeviceRow.ip_address == device.ip_address,
                    )
                )
            )
            if existing is not None:
                skipped += 1
                continue

            session.add(
                DeviceRow(
                    device_id=device.device_id,
                    name=device.name,
                    device_type=device.device_type,
                    ip_address=device.ip_address,
                    status=device.status,
                )
            )
            inserted += 1
        session.commit()
    except Exception:
        session.rollback()
        raise
    return inserted, skipped


def main() -> None:
    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        inserted, skipped = seed_devices(session)
    print(f"Seed complete: inserted={inserted}, skipped={skipped}")


if __name__ == "__main__":
    main()
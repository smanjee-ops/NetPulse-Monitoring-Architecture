import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.database import create_session_factory, engine
from app.db.models import AlertRow, DeviceRow


DEMO_MESSAGES = (
    "[NetPulse Hands-on 7 DEMO 01] Repeated connectivity interruption",
    "[NetPulse Hands-on 7 DEMO 02] Repeated connectivity interruption",
    "[NetPulse Hands-on 7 DEMO 03] Interface health warning",
    "[NetPulse Hands-on 7 DEMO 04] Device health warning",
)


def seed_demo_alerts(session: Session) -> tuple[int, int]:
    devices = session.scalars(select(DeviceRow.device_id).order_by(DeviceRow.device_id)).all()
    if not devices:
        raise ValueError("At least one existing device is required")
    primary = "RTR-101" if "RTR-101" in devices else devices[0]
    others = [device for device in devices if device != primary]
    targets = [primary, primary, others[0] if others else primary, others[1] if len(others) > 1 else primary]
    existing = set(session.scalars(select(AlertRow.message).where(AlertRow.message.in_(DEMO_MESSAGES))))
    now = datetime.now(timezone.utc)
    inserted = 0
    for index, (message, device_id) in enumerate(zip(DEMO_MESSAGES, targets)):
        if message not in existing:
            session.add(AlertRow(device_id=device_id, message=message, timestamp=now - timedelta(minutes=len(DEMO_MESSAGES) - index)))
            inserted += 1
    session.commit()
    return inserted, len(DEMO_MESSAGES) - inserted


def cleanup_demo_alerts(session: Session) -> int:
    result = session.execute(delete(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES)))
    session.commit()
    return result.rowcount


def backup_database(path: Path) -> Path:
    backup_path = path.with_name(f"{path.name}-backup-hands-on-7-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}")
    with backup_path.open("xb"):
        pass
    with sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True) as source:
        with sqlite3.connect(backup_path) as backup:
            source.backup(backup)
            if backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Database backup integrity check failed")
    return backup_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or remove NetPulse Hands-on 7 demo alerts")
    parser.add_argument("--cleanup", action="store_true", help="Remove only this script's demo alerts")
    args = parser.parse_args()
    database_path = Path("netpulse.db")
    if not database_path.is_file():
        raise SystemExit("Run from the project root with an existing netpulse.db")
    with sqlite3.connect(f"file:{database_path.resolve().as_posix()}?mode=ro", uri=True) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"devices", "alerts"}.issubset(tables):
            raise SystemExit("Existing devices and alerts tables are required")
    print(f"Backup: {backup_database(database_path)}")
    with create_session_factory(engine)() as session:
        if args.cleanup:
            print(f"Demo alerts removed: {cleanup_demo_alerts(session)}")
        else:
            inserted, skipped = seed_demo_alerts(session)
            print(f"Demo alerts: inserted={inserted}, skipped={skipped}")
            alerts = session.execute(select(AlertRow.id, AlertRow.device_id, AlertRow.message).where(AlertRow.message.in_(DEMO_MESSAGES)).order_by(AlertRow.id)).all()
            for alert in alerts:
                print(f"  id={alert.id} device={alert.device_id} {alert.message}")


if __name__ == "__main__":
    main()
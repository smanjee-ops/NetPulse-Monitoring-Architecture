from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy.orm import Session

from app.db.database import create_database_engine
from app.db.models import Base, DeviceRow
from app.models import DeviceResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


def main() -> None:
    with TemporaryDirectory() as temporary_directory:
        database_path = Path(temporary_directory) / "crud-demo.db"
        engine = create_database_engine(f"sqlite:///{database_path}")
        Base.metadata.create_all(bind=engine)

        with Session(engine) as session:
            repository = SQLAlchemyDeviceRepository(session)
            created = repository.add_device(
                DeviceResponse(
                    device_id="DEMO-101",
                    name="Demo Router",
                    device_type="router",
                    ip_address="192.168.10.101",
                    status="online",
                )
            )
            session.commit()
        print(f"Create: registered {created.device_id}")

        with Session(engine) as session:
            device = SQLAlchemyDeviceRepository(session).get_device("DEMO-101")
            print(f"Read: found {device.name} ({device.status})")

        with Session(engine) as session:
            repository = SQLAlchemyDeviceRepository(session)
            updated = repository.update_status("DEMO-101", "offline")
            session.commit()
            print(f"Update: changed {updated.device_id} to {updated.status}")

        with Session(engine) as session:
            device_row = session.get(DeviceRow, "DEMO-101")
            session.delete(device_row)
            session.commit()
            print("Delete: removed DEMO-101 from the temporary database")

        engine.dispose()


if __name__ == "__main__":
    main()
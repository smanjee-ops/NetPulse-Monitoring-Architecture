from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy.orm import Session

from app.db.database import create_database_engine, create_session_factory, get_session
from app.db.models import Base
from app.models import AlertResponse, DeviceResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


@pytest.fixture
def database_engine(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'repository.db'}")
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


def make_device() -> DeviceResponse:
    return DeviceResponse(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
        status="online",
    )


def test_device_persists_across_sessions(database_engine) -> None:
    session_factory = create_session_factory(database_engine)
    with session_factory() as session:
        SQLAlchemyDeviceRepository(session).add_device(make_device())
        session.commit()

    with session_factory() as session:
        device = SQLAlchemyDeviceRepository(session).get_device("RTR-101")
        assert device == make_device()


def test_status_and_alert_roll_back_together(database_engine) -> None:
    session_factory = create_session_factory(database_engine)
    with session_factory() as setup_session:
        SQLAlchemyDeviceRepository(setup_session).add_device(make_device())
        setup_session.commit()

    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(session_factory=session_factory)
        )
    )
    dependency = get_session(request)
    session: Session = next(dependency)
    repository = SQLAlchemyDeviceRepository(session)
    repository.update_status("RTR-101", "offline")
    repository.save_alert(
        AlertResponse(
            device_id="RTR-101",
            message="Device RTR-101 went offline",
            timestamp=datetime.now(timezone.utc),
        )
    )

    with pytest.raises(RuntimeError, match="injected failure"):
        dependency.throw(RuntimeError("injected failure"))

    with session_factory() as verification_session:
        verification_repository = SQLAlchemyDeviceRepository(verification_session)
        assert verification_repository.get_device("RTR-101").status == "online"
        assert verification_repository.list_alerts() == []
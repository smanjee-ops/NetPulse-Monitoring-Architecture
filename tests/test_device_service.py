import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def repository() -> InMemoryDeviceRepository:
    return InMemoryDeviceRepository()


@pytest.fixture
def service(repository: InMemoryDeviceRepository) -> DeviceService:
    return DeviceService(repository)


@pytest.fixture
def device() -> DeviceCreate:
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_register_and_get_device(service: DeviceService, device: DeviceCreate) -> None:
    registered = service.register(device)
    assert registered.status == "online"
    assert service.get(device.device_id) == registered
    assert service.list() == [registered]


def test_duplicate_registration(service: DeviceService, device: DeviceCreate) -> None:
    service.register(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)


def test_missing_device(service: DeviceService) -> None:
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")
    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", "offline")


def test_initial_offline_registration_has_no_alert(
    service: DeviceService, repository: InMemoryDeviceRepository, device: DeviceCreate
) -> None:
    service.register(device.model_copy(update={"status": "offline"}))
    assert repository.list_alerts() == []


def test_only_online_to_offline_creates_alert(
    service: DeviceService, repository: InMemoryDeviceRepository, device: DeviceCreate
) -> None:
    service.register(device)
    assert service.update_status(device.device_id, "offline").status == "offline"
    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert alerts[0].timestamp.utcoffset().total_seconds() == 0
    service.update_status(device.device_id, "offline")
    assert len(repository.list_alerts()) == 1
    service.update_status(device.device_id, "online")
    service.update_status(device.device_id, "offline")
    assert len(repository.list_alerts()) == 2


def test_repository_returns_copies(
    service: DeviceService, repository: InMemoryDeviceRepository, device: DeviceCreate
) -> None:
    registered = service.register(device)
    registered.status = "offline"
    assert service.get(device.device_id).status == "online"
    service.update_status(device.device_id, "offline")
    alerts = repository.list_alerts()
    alerts[0].message = "changed"
    alerts.clear()
    assert repository.list_alerts()[0].message != "changed"
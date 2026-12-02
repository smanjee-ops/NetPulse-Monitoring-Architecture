import asyncio

import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.probe import simulate_device_probe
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


def test_empty_summary(service: DeviceService) -> None:
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_populated_summary_uses_unique_sorted_types(
    service: DeviceService, device: DeviceCreate
) -> None:
    service.register(device)
    service.register(
        DeviceCreate(
            device_id="SW-102",
            name="Floor Switch",
            device_type="switch",
            ip_address="192.168.10.2",
        )
    )
    service.register(
        DeviceCreate(
            device_id="RTR-103",
            name="Backup Router",
            device_type="router",
            ip_address="192.168.10.3",
        )
    )
    service.update_status("RTR-101", "offline")
    summary = service.get_device_summary()
    assert summary.total_devices == 3
    assert summary.online_count == 2
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]


def test_simulated_probe_result() -> None:
    result = asyncio.run(simulate_device_probe("RTR-101"))
    assert result == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
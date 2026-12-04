from __future__ import annotations

import structlog

from app.events import create_offline_alert
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
    DeviceType,
)
from app.repositories.contracts import DeviceRepository


logger = structlog.get_logger("netpulse.services.device")


class DeviceAlreadyExistsError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} already exists")


class DeviceNotFoundError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} not found")


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        registered = self._repository.add_device(DeviceResponse(**device.model_dump()))
        logger.info(
            "device_registered",
            device_id=safe_device_id(registered.device_id),
        )
        return registered

    def list(
        self,
        *,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]:
        devices = sorted(
            self._repository.list_devices(), key=lambda device: device.device_id
        )
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [
                device for device in devices if device.device_type == device_type
            ]
        search_term = search.strip().casefold() if search else ""
        if search_term:
            devices = [
                device
                for device in devices
                if any(
                    search_term in value.casefold()
                    for value in (
                        device.device_id,
                        device.name,
                        device.device_type,
                        device.ip_address,
                    )
                )
            ]
        if limit is None:
            return devices[offset:]
        return devices[offset : offset + limit]

    def list_alerts(self) -> list[AlertResponse]:
        return self._repository.list_alerts()

    def get_device_summary(self) -> DeviceSummary:
        devices = self._repository.list_devices()
        status_counts = {"online": 0, "offline": 0}
        device_types = set()
        for device in devices:
            status_counts[device.status] += 1
            device_types.add(device.device_type)
        return DeviceSummary(
            total_devices=len(devices),
            online_count=status_counts["online"],
            offline_count=status_counts["offline"],
            device_types=sorted(device_types),
        )

    def get(self, device_id: str) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse:
        device = self.get(device_id)
        updated = self._repository.update_status(device_id, status)
        if updated is None:
            raise DeviceNotFoundError(device_id)
        if device.status != updated.status:
            logger.info(
                "device_status_changed",
                device_id=safe_device_id(device_id),
                status=updated.status,
            )
        if device.status == "online" and updated.status == "offline":
            create_offline_alert(self._repository, device_id)
            logger.info(
                "offline_alert_created",
                device_id=safe_device_id(device_id),
            )
        return updated
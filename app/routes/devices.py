from fastapi import APIRouter, Depends, Query, status
import structlog

from app.auth import get_current_user, require_admin
from app.dependencies import get_device_service
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
    DeviceType,
    ProbeResponse,
    StatusUpdate,
)
from app.services.probe import simulate_device_probe
from app.services.device_service import DeviceService


router = APIRouter()
logger = structlog.get_logger("netpulse.routes.devices")
DEFAULT_PAGE_SIZE = 20


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Device ID already exists"}},
    dependencies=[Depends(require_admin)],
)
def register_device(
    device: DeviceCreate, service: DeviceService = Depends(get_device_service)
) -> DeviceResponse:
    logger.info(
        "device_registration_requested",
        device_id=safe_device_id(device.device_id),
    )
    return service.register(device)


@router.get("/devices/summary", response_model=DeviceSummary, dependencies=[Depends(get_current_user)])
def get_device_summary(
    service: DeviceService = Depends(get_device_service),
) -> DeviceSummary:
    return service.get_device_summary()


@router.get("/devices", response_model=list[DeviceResponse], dependencies=[Depends(get_current_user)])
def list_devices(
    status: DeviceStatus | None = None,
    device_type: DeviceType | None = None,
    search: str | None = None,
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
    service: DeviceService = Depends(get_device_service),
) -> list[DeviceResponse]:
    page_limit = limit
    if page_limit is None and offset is not None:
        page_limit = DEFAULT_PAGE_SIZE
    return service.list(
        status=status,
        device_type=device_type,
        search=search,
        limit=page_limit,
        offset=offset or 0,
    )


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(get_current_user)],
)
def get_device(
    device_id: str, service: DeviceService = Depends(get_device_service)
) -> DeviceResponse:
    return service.get(device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(require_admin)],
)
def update_device_status(
    device_id: str,
    update: StatusUpdate,
    service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    return service.update_status(device_id, update.status)


@router.get(
    "/devices/{device_id}/probe",
    response_model=ProbeResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(get_current_user)],
)
async def probe_device(
    device_id: str, service: DeviceService = Depends(get_device_service)
) -> ProbeResponse:
    service.get(device_id)
    return await simulate_device_probe(device_id)


@router.get("/alerts", response_model=list[AlertResponse], dependencies=[Depends(get_current_user)])
def list_alerts(
    service: DeviceService = Depends(get_device_service),
) -> list[AlertResponse]:
    return service.list_alerts()


@router.get("/health", response_model=dict[str, str])
async def health() -> dict[str, str]:
    return {"status": "ok"}
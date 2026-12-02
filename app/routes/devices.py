from fastapi import APIRouter, Request, status

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummary,
    ProbeResponse,
    StatusUpdate,
)
from app.services.probe import simulate_device_probe


router = APIRouter()


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Device ID already exists"}},
)
async def register_device(device: DeviceCreate, request: Request) -> DeviceResponse:
    return request.app.state.device_service.register(device)


@router.get("/devices/summary", response_model=DeviceSummary)
async def get_device_summary(request: Request) -> DeviceSummary:
    return request.app.state.device_service.get_device_summary()


@router.get("/devices", response_model=list[DeviceResponse])
async def list_devices(request: Request) -> list[DeviceResponse]:
    return request.app.state.device_service.list()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
async def get_device(device_id: str, request: Request) -> DeviceResponse:
    return request.app.state.device_service.get(device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
async def update_device_status(
    device_id: str, update: StatusUpdate, request: Request
) -> DeviceResponse:
    return request.app.state.device_service.update_status(device_id, update.status)


@router.get(
    "/devices/{device_id}/probe",
    response_model=ProbeResponse,
    responses={404: {"description": "Device not found"}},
)
async def probe_device(device_id: str, request: Request) -> ProbeResponse:
    request.app.state.device_service.get(device_id)
    return await simulate_device_probe(device_id)


@router.get("/alerts", response_model=list[AlertResponse])
async def list_alerts(request: Request) -> list[AlertResponse]:
    return request.app.state.device_repository.list_alerts()


@router.get("/health", response_model=dict[str, str])
async def health() -> dict[str, str]:
    return {"status": "ok"}
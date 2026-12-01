from fastapi import APIRouter, HTTPException, Request, status

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


router = APIRouter()


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Device ID already exists"}},
)
async def register_device(device: DeviceCreate, request: Request) -> DeviceResponse:
    try:
        return request.app.state.device_service.register(device)
    except DeviceAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail="Device ID already exists") from exc


@router.get("/devices", response_model=list[DeviceResponse])
async def list_devices(request: Request) -> list[DeviceResponse]:
    return request.app.state.device_service.list()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
async def get_device(device_id: str, request: Request) -> DeviceResponse:
    try:
        return request.app.state.device_service.get(device_id)
    except DeviceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Device not found") from exc


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
async def update_device_status(
    device_id: str, update: StatusUpdate, request: Request
) -> DeviceResponse:
    try:
        return request.app.state.device_service.update_status(device_id, update.status)
    except DeviceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Device not found") from exc


@router.get("/alerts", response_model=list[AlertResponse])
async def list_alerts(request: Request) -> list[AlertResponse]:
    return request.app.state.device_repository.list_alerts()


@router.get("/health", response_model=dict[str, str])
async def health() -> dict[str, str]:
    return {"status": "ok"}
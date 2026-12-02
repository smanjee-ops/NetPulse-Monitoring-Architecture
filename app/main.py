from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


def create_app() -> FastAPI:
    application = FastAPI(title="NetPulse", version="1.0.0")
    repository = InMemoryDeviceRepository()
    application.state.device_repository = repository
    application.state.device_service = DeviceService(repository)

    @application.exception_handler(DeviceAlreadyExistsError)
    async def device_already_exists_handler(
        request: Request, exc: DeviceAlreadyExistsError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(DeviceNotFoundError)
    async def device_not_found_handler(
        request: Request, exc: DeviceNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    application.include_router(router)
    return application


app = create_app()
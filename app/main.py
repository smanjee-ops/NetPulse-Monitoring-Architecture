from fastapi import FastAPI

from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import router
from app.services.device_service import DeviceService


def create_app() -> FastAPI:
    application = FastAPI(title="NetPulse", version="1.0.0")
    repository = InMemoryDeviceRepository()
    application.state.device_repository = repository
    application.state.device_service = DeviceService(repository)
    application.include_router(router)
    return application


app = create_app()
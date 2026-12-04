from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.models import DeviceAnalytics
from app.repositories.analytics_repository import AnalyticsRepository


router = APIRouter()


@router.get("/analytics/devices", response_model=DeviceAnalytics)
def device_analytics(session: Session = Depends(get_session)) -> DeviceAnalytics:
    return AnalyticsRepository(session).devices()
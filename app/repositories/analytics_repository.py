from datetime import timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.db.models import AlertRow, DeviceRow
from app.models import DeviceAnalytics, DeviceAlertCount, DeviceTypeAnalytics, LatestDeviceAlert


class AnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def devices(self) -> DeviceAnalytics:
        totals = self._session.execute(
            select(
                func.count(DeviceRow.device_id),
                func.count().filter(DeviceRow.status == "online"),
                func.count().filter(DeviceRow.status == "offline"),
            )
        ).one()
        grouped = self._session.execute(
            select(
                DeviceRow.device_type,
                func.sum(case((DeviceRow.status == "online", 1), else_=0)),
                func.sum(case((DeviceRow.status == "offline", 1), else_=0)),
            )
            .group_by(DeviceRow.device_type)
            .order_by(DeviceRow.device_type)
        ).all()
        alert_count = func.count(AlertRow.id)
        counts = (
            select(DeviceRow.device_id, DeviceRow.name, alert_count.label("alert_count"))
            .outerjoin(AlertRow, DeviceRow.device_id == AlertRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
        )
        per_device = self._session.execute(counts.order_by(DeviceRow.device_id)).all()
        repeated = self._session.execute(
            select(DeviceRow.device_id, DeviceRow.name, alert_count.label("alert_count"))
            .join(AlertRow, DeviceRow.device_id == AlertRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .having(alert_count > 1)
            .order_by(alert_count.desc(), DeviceRow.device_id)
        ).all()
        candidate = aliased(AlertRow)
        newer_alert = (
            select(candidate.id)
            .where(
                candidate.device_id == AlertRow.device_id,
                or_(
                    candidate.timestamp > AlertRow.timestamp,
                    and_(candidate.timestamp == AlertRow.timestamp, candidate.id > AlertRow.id),
                ),
            )
            .correlate(AlertRow)
            .exists()
        )
        latest = self._session.execute(
            select(AlertRow, DeviceRow.name)
            .join(DeviceRow, AlertRow.device_id == DeviceRow.device_id)
            .where(~newer_alert)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        ).all()
        return DeviceAnalytics(
            total_devices=totals[0], online_count=totals[1], offline_count=totals[2],
            by_type=[DeviceTypeAnalytics(device_type=row[0], online=row[1], offline=row[2]) for row in grouped],
            total_alerts=self._session.scalar(select(func.count(AlertRow.id))) or 0,
            alerts_per_device=[DeviceAlertCount(device_id=row[0], name=row[1], alert_count=row[2]) for row in per_device],
            repeated_alert_devices=[DeviceAlertCount(device_id=row[0], name=row[1], alert_count=row[2]) for row in repeated],
            latest_alerts=[LatestDeviceAlert(id=alert.id, device_id=alert.device_id, name=name, message=alert.message, timestamp=alert.timestamp.replace(tzinfo=timezone.utc) if alert.timestamp.tzinfo is None else alert.timestamp) for alert, name in latest],
        )
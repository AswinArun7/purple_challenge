from app.core.database import Base
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text
from sqlalchemy.sql import func
import enum


class AlertSeverity(str, enum.Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class AlertType(str, enum.Enum):
    QUEUE_CONGESTION = "QUEUE_CONGESTION"
    FOOTFALL_SPIKE = "FOOTFALL_SPIKE"
    DWELL_ANOMALY = "DWELL_ANOMALY"
    LOW_ACTIVITY = "LOW_ACTIVITY"
    ZONE_OVERCROWDING = "ZONE_OVERCROWDING"
    SYSTEM_ALERT = "SYSTEM_ALERT"


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(String(100), unique=True, index=True, nullable=False)
    alert_type = Column(String(50), nullable=False)
    severity = Column(String(20), nullable=False)
    zone = Column(String(100), nullable=True)
    message = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=True)
    resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<Alert(alert_id={self.alert_id}, severity={self.severity}, type={self.alert_type})>"

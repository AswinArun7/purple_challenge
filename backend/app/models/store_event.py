from app.core.database import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, Enum
from sqlalchemy.sql import func
import enum


class EventType(str, enum.Enum):
    STORE_ENTRY = "STORE_ENTRY"
    STORE_EXIT = "STORE_EXIT"
    ZONE_ENTER = "ZONE_ENTER"
    ZONE_EXIT = "ZONE_EXIT"
    QUEUE_ALERT = "QUEUE_ALERT"
    DWELL_ALERT = "DWELL_ALERT"
    FOOTFALL_SPIKE = "FOOTFALL_SPIKE"


class StoreEvent(Base):
    __tablename__ = "store_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String(100), unique=True, index=True, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False)
    customer_id = Column(String(50), index=True, nullable=False)
    event_type = Column(String(30), nullable=False)
    zone = Column(String(100), nullable=True)
    confidence = Column(Float, default=1.0)
    track_id = Column(Integer, nullable=True)
    bbox = Column(JSON, nullable=True)          # [x1, y1, x2, y2]
    frame_number = Column(Integer, nullable=True)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<StoreEvent(event_id={self.event_id}, type={self.event_type}, customer={self.customer_id})>"

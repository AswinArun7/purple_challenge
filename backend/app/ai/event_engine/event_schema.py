"""
Unified Event Schema for the Purplle Store Intelligence AI Pipeline.

This module defines the canonical event format that flows through the system:
  CCTV → YOLOv11 → ByteTrack → EventEngine → Analytics → DB → API → Dashboard
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field
import uuid


class EventType(str, Enum):
    """All possible event types emitted by the AI pipeline."""
    STORE_ENTRY = "STORE_ENTRY"
    STORE_EXIT = "STORE_EXIT"
    ZONE_ENTER = "ZONE_ENTER"
    ZONE_EXIT = "ZONE_EXIT"
    QUEUE_ALERT = "QUEUE_ALERT"
    DWELL_ALERT = "DWELL_ALERT"
    FOOTFALL_SPIKE = "FOOTFALL_SPIKE"


class BoundingBox(BaseModel):
    """Person detection bounding box from YOLOv11."""
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def center(self) -> tuple:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)

    @property
    def area(self) -> float:
        return (self.x2 - self.x1) * (self.y2 - self.y1)


class StoreEvent(BaseModel):
    """
    Canonical event format for all AI pipeline events.
    Every detection → track → zone transition → alert is expressed as a StoreEvent.
    """
    event_id: str = Field(default_factory=lambda: f"evt_{uuid.uuid4().hex[:8]}")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    customer_id: str                              # e.g. "cust_12"
    event_type: EventType
    zone: Optional[str] = None                   # e.g. "Skincare", "Billing"
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    track_id: Optional[int] = None               # ByteTrack track ID
    bbox: Optional[BoundingBox] = None           # Detection bounding box
    frame_number: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        use_enum_values = True

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "timestamp": self.timestamp.isoformat(),
            "customer_id": self.customer_id,
            "event_type": self.event_type,
            "zone": self.zone,
            "confidence": self.confidence,
            "track_id": self.track_id,
            "bbox": self.bbox.dict() if self.bbox else None,
            "frame_number": self.frame_number,
            "metadata": self.metadata,
        }


class EventBatch(BaseModel):
    """Batch of events from a single video frame processing cycle."""
    frame_number: int
    timestamp: datetime
    fps: float = 25.0
    events: List[StoreEvent] = Field(default_factory=list)
    active_tracks: int = 0
    processing_time_ms: float = 0.0

    def add_event(self, event: StoreEvent):
        self.events.append(event)
        return self

"""
Event Processor — Core of the AI Pipeline Event Engine.

Converts raw ByteTrack outputs into meaningful store events:
  - Detects zone entry/exit via polygon containment
  - Tracks customer dwell time per zone
  - Monitors queue lengths
  - Emits DWELL_ALERT and QUEUE_ALERT events
"""

from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging
import uuid

from app.ai.event_engine.event_schema import StoreEvent, EventType, BoundingBox, EventBatch

logger = logging.getLogger(__name__)

# Store zone polygons (pixel coordinates on a 1280x720 frame)
ZONE_POLYGONS: Dict[str, List[Tuple[float, float]]] = {
    "Skincare":      [(0, 0),   (400, 0),   (400, 360), (0, 360)],
    "Makeup":        [(400, 0),  (800, 0),   (800, 360), (400, 360)],
    "Haircare":      [(800, 0),  (1280, 0),  (1280, 360), (800, 360)],
    "Fragrance":     [(0, 360),  (320, 360), (320, 720), (0, 720)],
    "Personal Care": [(320, 360),(800, 360), (800, 720), (320, 720)],
    "Billing":       [(800, 360),(1280, 360),(1280, 720), (800, 720)],
}

# Thresholds
DWELL_ALERT_THRESHOLD_MINUTES = 12.0   # Alert if customer stays in one zone > 12 min
QUEUE_ALERT_THRESHOLD = 7              # Alert if queue length > 7 customers


def point_in_polygon(point: Tuple[float, float], polygon: List[Tuple[float, float]]) -> bool:
    """Ray-casting algorithm for point-in-polygon test."""
    x, y = point
    n = len(polygon)
    inside = False
    px, py = polygon[0]
    for i in range(1, n + 1):
        qx, qy = polygon[i % n]
        if ((py > y) != (qy > y)) and (x < (qx - px) * (y - py) / (qy - py) + px):
            inside = not inside
        px, py = qx, qy
    return inside


def get_zone_for_position(position: Tuple[float, float]) -> Optional[str]:
    """Determine which store zone a position belongs to."""
    for zone_name, polygon in ZONE_POLYGONS.items():
        if point_in_polygon(position, polygon):
            return zone_name
    return None


class CustomerTrackState:
    """Tracks the in-memory state of a single customer's journey."""
    def __init__(self, customer_id: str, track_id: int, entry_time: datetime):
        self.customer_id = customer_id
        self.track_id = track_id
        self.entry_time = entry_time
        self.current_zone: Optional[str] = None
        self.zone_entry_time: Optional[datetime] = None
        self.journey_path: List[str] = []
        self.zone_dwell_times: Dict[str, float] = {}  # zone -> total minutes
        self.last_seen: datetime = entry_time
        self.is_active: bool = True


class EventProcessor:
    """
    Core event processing engine.
    Maintains state of all active tracks and emits StoreEvents.
    """

    def __init__(self):
        self._tracks: Dict[int, CustomerTrackState] = {}  # track_id -> state
        self._customer_counter: int = 0
        self._frame_counter: int = 0
        logger.info("EventProcessor initialized")

    def _get_or_create_track(self, track_id: int, timestamp: datetime) -> CustomerTrackState:
        if track_id not in self._tracks:
            self._customer_counter += 1
            customer_id = f"cust_{self._customer_counter:04d}"
            state = CustomerTrackState(customer_id, track_id, timestamp)
            self._tracks[track_id] = state
            logger.debug(f"New customer track: {customer_id} (track_id={track_id})")
        return self._tracks[track_id]

    def process_frame(
        self,
        frame_number: int,
        timestamp: datetime,
        active_track_ids: List[int],
        track_positions: Dict[int, Tuple[float, float]],  # track_id -> (cx, cy)
        fps: float = 25.0
    ) -> EventBatch:
        """
        Process a single frame of tracking data and emit events.
        """
        self._frame_counter = frame_number
        batch = EventBatch(frame_number=frame_number, timestamp=timestamp, fps=fps)
        batch.active_tracks = len(active_track_ids)

        current_track_ids = set(active_track_ids)

        # Detect new entries (new track IDs)
        for track_id in current_track_ids:
            if track_id not in self._tracks:
                state = self._get_or_create_track(track_id, timestamp)
                entry_event = StoreEvent(
                    customer_id=state.customer_id,
                    event_type=EventType.STORE_ENTRY,
                    timestamp=timestamp,
                    track_id=track_id,
                    confidence=0.97,
                    metadata={"frame": frame_number}
                )
                batch.add_event(entry_event)

        # Process zone transitions
        for track_id, position in track_positions.items():
            state = self._get_or_create_track(track_id, timestamp)
            state.last_seen = timestamp
            current_zone = get_zone_for_position(position)

            if current_zone != state.current_zone:
                # Zone exit event
                if state.current_zone is not None:
                    dwell = (timestamp - state.zone_entry_time).total_seconds() / 60.0
                    state.zone_dwell_times[state.current_zone] = (
                        state.zone_dwell_times.get(state.current_zone, 0) + dwell
                    )
                    exit_event = StoreEvent(
                        customer_id=state.customer_id,
                        event_type=EventType.ZONE_EXIT,
                        zone=state.current_zone,
                        timestamp=timestamp,
                        track_id=track_id,
                        confidence=0.93,
                        metadata={"dwell_minutes": round(dwell, 2)}
                    )
                    batch.add_event(exit_event)

                # Zone enter event
                if current_zone is not None:
                    state.zone_entry_time = timestamp
                    if current_zone not in state.journey_path:
                        state.journey_path.append(current_zone)

                    enter_event = StoreEvent(
                        customer_id=state.customer_id,
                        event_type=EventType.ZONE_ENTER,
                        zone=current_zone,
                        timestamp=timestamp,
                        track_id=track_id,
                        confidence=0.95,
                    )
                    batch.add_event(enter_event)

                state.current_zone = current_zone

            # Check for dwell alert
            if (state.current_zone == "Billing" and state.zone_entry_time):
                dwell_so_far = (timestamp - state.zone_entry_time).total_seconds() / 60.0
                if dwell_so_far > DWELL_ALERT_THRESHOLD_MINUTES:
                    dwell_event = StoreEvent(
                        customer_id=state.customer_id,
                        event_type=EventType.DWELL_ALERT,
                        zone=state.current_zone,
                        timestamp=timestamp,
                        track_id=track_id,
                        confidence=1.0,
                        metadata={"dwell_minutes": round(dwell_so_far, 2)}
                    )
                    batch.add_event(dwell_event)

        # Detect exits (tracks that disappeared)
        disappeared = set(self._tracks.keys()) - current_track_ids
        for track_id in disappeared:
            state = self._tracks[track_id]
            if state.is_active:
                state.is_active = False
                exit_event = StoreEvent(
                    customer_id=state.customer_id,
                    event_type=EventType.STORE_EXIT,
                    timestamp=timestamp,
                    track_id=track_id,
                    confidence=0.91,
                    metadata={
                        "total_dwell_minutes": round(
                            (timestamp - state.entry_time).total_seconds() / 60.0, 2
                        ),
                        "zones_visited": state.journey_path
                    }
                )
                batch.add_event(exit_event)

        # Queue monitoring (Billing zone density)
        billing_customers = sum(
            1 for tid, pos in track_positions.items()
            if get_zone_for_position(pos) == "Billing"
        )
        if billing_customers > QUEUE_ALERT_THRESHOLD:
            queue_event = StoreEvent(
                customer_id="system",
                event_type=EventType.QUEUE_ALERT,
                zone="Billing",
                timestamp=timestamp,
                confidence=1.0,
                metadata={"queue_length": billing_customers}
            )
            batch.add_event(queue_event)

        return batch

    def get_active_customers(self) -> List[CustomerTrackState]:
        return [s for s in self._tracks.values() if s.is_active]

    def get_all_customers(self) -> List[CustomerTrackState]:
        return list(self._tracks.values())

"""
pipeline/zones.py
=================
Zone Engine — Polygon-based zone detection, dwell tracking, and line crossing

Responsibilities:
  1. Point-in-polygon test for all defined store zones
  2. Track zone state (current zone, dwell time)
  3. Emit zone events: ZONE_ENTER, ZONE_EXIT, ZONE_DWELL (every 30s)
  4. Entry/exit line crossing detection (direction-aware)
  5. Billing queue depth tracking → BILLING_QUEUE_JOIN / BILLING_QUEUE_ABANDON

Zone polygon coordinates must match the calibrated camera perspective.
Use a homography matrix if the camera has significant perspective distortion.

Line crossing algorithm:
  For each track, we store its previous center position.
  On each update, we check if the line segment (prev→curr) crosses
  the virtual entry line segment. The crossing direction determines
  ENTRY vs EXIT using the configured ENTRY_DIRECTION vector.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from pipeline.config import (
    ZONE_POLYGONS,
    ENTRY_LINE,
    ENTRY_DIRECTION,
    ZONE_DWELL_EMIT_INTERVAL_SEC,
    ZONE_ENTER_HOLD_FRAMES,
    BILLING_QUEUE_ABANDON_SECONDS,
    BILLING_ZONE_ID,
)

logger = logging.getLogger(__name__)


# ─── Geometry Utilities ───────────────────────────────────────────────────────

def point_in_polygon(
    point: Tuple[float, float],
    polygon: List[Tuple[int, int]],
) -> bool:
    """
    Ray-casting algorithm for point-in-polygon test.
    Returns True if point is inside the polygon.
    O(n) where n = number of vertices.
    """
    px, py = point
    n = len(polygon)
    inside = False
    x0, y0 = polygon[0]
    for i in range(1, n + 1):
        x1, y1 = polygon[i % n]
        if ((y0 > py) != (y1 > py)) and (px < (x1 - x0) * (py - y0) / (y1 - y0) + x0):
            inside = not inside
        x0, y0 = x1, y1
    return inside


def segments_intersect(
    p1: Tuple[float, float], p2: Tuple[float, float],
    p3: Tuple[float, float], p4: Tuple[float, float],
) -> bool:
    """
    Returns True if line segment p1→p2 intersects segment p3→p4.
    Uses the cross-product orientation test.
    """
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    d1 = cross(p3, p4, p1)
    d2 = cross(p3, p4, p2)
    d3 = cross(p1, p2, p3)
    d4 = cross(p1, p2, p4)

    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and \
       ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
        return True
    return False


def crossing_direction(
    prev: Tuple[float, float],
    curr: Tuple[float, float],
    entry_direction: Tuple[int, int],
) -> str:
    """
    Given track movement prev→curr and the entry direction vector,
    return "ENTRY", "EXIT", or "NONE".

    entry_direction points INTO the store (e.g., (0, 1) for downward).
    If dot(movement_vector, entry_direction) > 0 → ENTRY.
    """
    dx = curr[0] - prev[0]
    dy = curr[1] - prev[1]
    dot = dx * entry_direction[0] + dy * entry_direction[1]
    if dot > 0:
        return "ENTRY"
    elif dot < 0:
        return "EXIT"
    return "NONE"


# ─── Zone State Per Track ─────────────────────────────────────────────────────

@dataclass
class TrackZoneState:
    track_id: int
    current_zone: Optional[str] = None
    zone_enter_ts: Optional[float] = None
    last_dwell_emit_ts: Optional[float] = None
    in_zone_frame_count: int = 0       # consecutive frames in candidate zone
    candidate_zone: Optional[str] = None  # zone pending ZONE_ENTER_HOLD_FRAMES

    prev_center: Optional[Tuple[float, float]] = None
    has_crossed_entry_line: bool = False    # set True after first ENTRY emit


@dataclass
class ZoneEvent:
    """Output event from the zone engine."""
    event_type: str          # ZONE_ENTER | ZONE_EXIT | ZONE_DWELL | ENTRY | EXIT
    track_id: int
    zone_id: Optional[str]
    timestamp: float
    dwell_ms: Optional[int] = None   # for ZONE_EXIT and ZONE_DWELL
    metadata: dict = field(default_factory=dict)


# ─── Billing Queue State ──────────────────────────────────────────────────────

@dataclass
class BillingQueueEntry:
    track_id: int
    join_ts: float
    visitor_id: Optional[str] = None


# ─── Zone Engine ──────────────────────────────────────────────────────────────

class ZoneEngine:
    """
    Per-track zone state machine + entry/exit line crossing detection.

    Maintains state between frames.
    Call update() on every frame with current track positions.
    Collect returned ZoneEvents and forward to emit.py.
    """

    def __init__(
        self,
        zone_polygons: Optional[Dict[str, List[Tuple[int, int]]]] = None,
        entry_line: Optional[List[Tuple[int, int]]] = None,
        entry_direction: Optional[Tuple[int, int]] = None,
        dwell_interval_sec: int = ZONE_DWELL_EMIT_INTERVAL_SEC,
        enter_hold_frames: int = ZONE_ENTER_HOLD_FRAMES,
    ):
        self.zone_polygons   = zone_polygons or ZONE_POLYGONS
        self.entry_line      = entry_line or ENTRY_LINE
        self.entry_direction = entry_direction or ENTRY_DIRECTION
        self.dwell_interval  = dwell_interval_sec
        self.enter_hold      = enter_hold_frames

        # Per-track state
        self._states: Dict[int, TrackZoneState] = {}

        # Billing queue
        self._billing_queue: Dict[int, BillingQueueEntry] = {}

    # ── Main Update ────────────────────────────────────────────────────────────

    def update(
        self,
        track_id: int,
        center: Tuple[float, float],
        timestamp: float,
        visitor_id: Optional[str] = None,
    ) -> List[ZoneEvent]:
        """
        Process one track's position for one frame.
        Returns a list of zone events (may be empty, one, or several).
        """
        events: List[ZoneEvent] = []

        if track_id not in self._states:
            self._states[track_id] = TrackZoneState(track_id=track_id)

        state = self._states[track_id]

        # ── Entry/Exit Line Crossing ─────────────────────────────────────────
        if state.prev_center is not None:
            crossing = self._check_line_crossing(state.prev_center, center)
            if crossing in ("ENTRY", "EXIT"):
                events.append(ZoneEvent(
                    event_type=crossing,
                    track_id=track_id,
                    zone_id="ENTRANCE" if crossing == "ENTRY" else None,
                    timestamp=timestamp,
                    metadata={"prev_center": state.prev_center, "curr_center": center},
                ))
                state.has_crossed_entry_line = True

        state.prev_center = center

        # ── Zone Detection ──────────────────────────────────────────────────
        detected_zone = self._get_zone(center)

        # Hold logic: require ENTER_HOLD_FRAMES consecutive frames before emitting
        if detected_zone == state.candidate_zone:
            state.in_zone_frame_count += 1
        else:
            state.candidate_zone = detected_zone
            state.in_zone_frame_count = 1

        confirmed_zone = (
            state.candidate_zone
            if state.in_zone_frame_count >= self.enter_hold
            else state.current_zone
        )

        # Zone transition
        if confirmed_zone != state.current_zone:
            # ZONE_EXIT from old zone
            if state.current_zone is not None:
                dwell_ms = self._dwell_ms(state.zone_enter_ts, timestamp)
                events.append(ZoneEvent(
                    event_type="ZONE_EXIT",
                    track_id=track_id,
                    zone_id=state.current_zone,
                    timestamp=timestamp,
                    dwell_ms=dwell_ms,
                ))
                # Handle billing queue exit
                if state.current_zone == BILLING_ZONE_ID:
                    events.extend(
                        self._handle_billing_exit(track_id, timestamp, visitor_id)
                    )

            # ZONE_ENTER to new zone
            if confirmed_zone is not None:
                events.append(ZoneEvent(
                    event_type="ZONE_ENTER",
                    track_id=track_id,
                    zone_id=confirmed_zone,
                    timestamp=timestamp,
                ))
                state.zone_enter_ts = timestamp
                state.last_dwell_emit_ts = timestamp
                # Handle billing queue join
                if confirmed_zone == BILLING_ZONE_ID:
                    events.extend(
                        self._handle_billing_join(track_id, timestamp, visitor_id)
                    )

            state.current_zone = confirmed_zone

        # ── ZONE_DWELL (periodic while in zone) ─────────────────────────────
        if (
            state.current_zone is not None
            and state.last_dwell_emit_ts is not None
        ):
            elapsed = timestamp - state.last_dwell_emit_ts
            if elapsed >= self.dwell_interval:
                dwell_ms = self._dwell_ms(state.zone_enter_ts, timestamp)
                events.append(ZoneEvent(
                    event_type="ZONE_DWELL",
                    track_id=track_id,
                    zone_id=state.current_zone,
                    timestamp=timestamp,
                    dwell_ms=dwell_ms,
                ))
                state.last_dwell_emit_ts = timestamp
                logger.debug(
                    "ZONE_DWELL: track=%d zone=%s dwell=%.1fs",
                    track_id, state.current_zone, (dwell_ms or 0) / 1000,
                )

        return events

    def on_track_dead(
        self,
        track_id: int,
        timestamp: float,
        visitor_id: Optional[str] = None,
    ) -> List[ZoneEvent]:
        """
        Called when a track is marked DEAD.
        Emits a final ZONE_EXIT if the track was inside a zone.
        Also handles billing queue abandonment.
        """
        events: List[ZoneEvent] = []
        state = self._states.pop(track_id, None)
        if state is None:
            return events

        if state.current_zone is not None:
            dwell_ms = self._dwell_ms(state.zone_enter_ts, timestamp)
            events.append(ZoneEvent(
                event_type="ZONE_EXIT",
                track_id=track_id,
                zone_id=state.current_zone,
                timestamp=timestamp,
                dwell_ms=dwell_ms,
            ))
            if state.current_zone == BILLING_ZONE_ID:
                events.extend(
                    self._handle_billing_exit(track_id, timestamp, visitor_id, abandoned=True)
                )

        return events

    # ── Billing Queue ─────────────────────────────────────────────────────────

    def _handle_billing_join(
        self,
        track_id: int,
        timestamp: float,
        visitor_id: Optional[str],
    ) -> List[ZoneEvent]:
        self._billing_queue[track_id] = BillingQueueEntry(
            track_id=track_id,
            join_ts=timestamp,
            visitor_id=visitor_id,
        )
        queue_depth = len(self._billing_queue)
        logger.debug("Billing queue join: track=%d depth=%d", track_id, queue_depth)
        return [ZoneEvent(
            event_type="BILLING_QUEUE_JOIN",
            track_id=track_id,
            zone_id=BILLING_ZONE_ID,
            timestamp=timestamp,
            metadata={"queue_depth": queue_depth},
        )]

    def _handle_billing_exit(
        self,
        track_id: int,
        timestamp: float,
        visitor_id: Optional[str],
        abandoned: bool = False,
    ) -> List[ZoneEvent]:
        entry = self._billing_queue.pop(track_id, None)
        if entry is None:
            return []

        wait_sec = timestamp - entry.join_ts
        # Abandon if they left before being served (short wait)
        is_abandon = abandoned or wait_sec < BILLING_QUEUE_ABANDON_SECONDS

        event_type = "BILLING_QUEUE_ABANDON" if is_abandon else "BILLING_QUEUE_JOIN"
        # We emit ABANDON if the person left queue early
        if is_abandon and not abandoned:
            # Short wait but natural exit — not an abandon
            return []

        if is_abandon:
            queue_depth = len(self._billing_queue)
            logger.debug(
                "Billing queue abandon: track=%d wait=%.1fs depth=%d",
                track_id, wait_sec, queue_depth,
            )
            return [ZoneEvent(
                event_type="BILLING_QUEUE_ABANDON",
                track_id=track_id,
                zone_id=BILLING_ZONE_ID,
                timestamp=timestamp,
                dwell_ms=int(wait_sec * 1000),
                metadata={"queue_depth": len(self._billing_queue), "wait_sec": round(wait_sec, 1)},
            )]

        return []

    def get_billing_queue_depth(self) -> int:
        return len(self._billing_queue)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _get_zone(self, center: Tuple[float, float]) -> Optional[str]:
        """Returns the zone name for a given center point, or None."""
        for zone_name, polygon in self.zone_polygons.items():
            if point_in_polygon(center, polygon):
                return zone_name
        return None

    def _check_line_crossing(
        self,
        prev: Tuple[float, float],
        curr: Tuple[float, float],
    ) -> str:
        """Returns 'ENTRY', 'EXIT', or 'NONE'."""
        line_p1 = tuple(self.entry_line[0])
        line_p2 = tuple(self.entry_line[1])

        if not segments_intersect(prev, curr, line_p1, line_p2):
            return "NONE"

        return crossing_direction(prev, curr, self.entry_direction)

    @staticmethod
    def _dwell_ms(enter_ts: Optional[float], exit_ts: float) -> Optional[int]:
        if enter_ts is None:
            return None
        return int((exit_ts - enter_ts) * 1000)

    def get_track_zone(self, track_id: int) -> Optional[str]:
        state = self._states.get(track_id)
        return state.current_zone if state else None

    def active_track_count(self) -> int:
        return len(self._states)

    def summary(self) -> dict:
        return {
            "active_tracks_in_zones": self.active_track_count(),
            "billing_queue_depth": self.get_billing_queue_depth(),
            "zones": list(self.zone_polygons.keys()),
        }

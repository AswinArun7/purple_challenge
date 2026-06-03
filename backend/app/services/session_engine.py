"""
backend/app/services/session_engine.py
=======================================
Visitor Session Engine

Reconstructs complete visitor sessions from the raw event stream.

A "session" is the full lifecycle of one visitor:
  ENTRY → [ZONE_ENTER/EXIT/DWELL]* → [BILLING_QUEUE_JOIN]? → EXIT

Key rules:
  - Staff events (is_staff=True) are excluded from all sessions
  - REENTRY creates a new session but links to the same visitor_id
  - A session without EXIT is considered "open" (visitor still in store)
  - Sessions are deduplicated: REENTRY does not double-count the visitor
    in unique_visitor metrics — only unique visitor_ids are counted

Architecture:
  - EventStore: in-memory ring buffer of raw IngestEvent objects
  - SessionEngine: groups events by visitor_id → builds SessionRecord objects
  - SessionStore: dict[visitor_id → List[SessionRecord]] for analytics queries

This engine is intentionally stateless between HTTP calls — it always
recomputes from the EventStore for correctness. At scale, add caching.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ─── Raw Event Store ─────────────────────────────────────────────────────────
# Thread-safe in-memory store for ingested events (no DB required).
# In production, replace with DB query.

from app.api.events import IngestEvent   # re-use validated schema

_EVENT_STORE: List[IngestEvent] = []
_MAX_EVENTS = 100_000   # rolling buffer


def append_event(event: IngestEvent) -> None:
    """Called by the ingest endpoint after validation."""
    global _EVENT_STORE
    _EVENT_STORE.append(event)
    if len(_EVENT_STORE) > _MAX_EVENTS:
        _EVENT_STORE = _EVENT_STORE[-_MAX_EVENTS:]


def get_all_events() -> List[IngestEvent]:
    return list(_EVENT_STORE)


def get_events_since(since: datetime) -> List[IngestEvent]:
    result = []
    for e in _EVENT_STORE:
        ts = _parse_ts(e.timestamp)
        if ts >= since:
            result.append(e)
    return result


def get_last_event_timestamp() -> Optional[datetime]:
    if not _EVENT_STORE:
        return None
    return _parse_ts(_EVENT_STORE[-1].timestamp)


def clear_event_store() -> None:
    """Used in tests only."""
    global _EVENT_STORE
    _EVENT_STORE = []


def _parse_ts(ts_str: str) -> datetime:
    return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))


# ─── Session Data Model ───────────────────────────────────────────────────────

@dataclass
class SessionRecord:
    """
    Represents one visitor's complete or open store visit.
    One visitor_id may have multiple sessions (re-entries).
    """
    visitor_id: str
    session_index: int          # 0 = first visit, 1 = first re-entry, etc.
    session_start: datetime
    session_end:   Optional[datetime] = None

    zones_visited:       List[str] = field(default_factory=list)
    zone_dwell_ms:       Dict[str, int] = field(default_factory=dict)   # zone → total ms
    billing_reached:     bool = False
    purchase_completed:  bool = False   # set by POS correlation engine
    reentry:             bool = False   # True if session_index > 0
    is_staff:            bool = False
    confidence:          float = 1.0

    # Funnel tracking
    entered_billing_queue: bool = False
    abandoned_billing:     bool = False

    @property
    def is_open(self) -> bool:
        return self.session_end is None

    @property
    def dwell_sec(self) -> Optional[float]:
        if self.session_end is None:
            return None
        return (self.session_end - self.session_start).total_seconds()

    @property
    def total_dwell_ms(self) -> int:
        return sum(self.zone_dwell_ms.values())

    def add_zone(self, zone: str) -> None:
        if zone not in self.zones_visited:
            self.zones_visited.append(zone)
        if zone == "BILLING":
            self.billing_reached = True

    def add_dwell(self, zone: str, dwell_ms: int) -> None:
        self.zone_dwell_ms[zone] = self.zone_dwell_ms.get(zone, 0) + dwell_ms

    def to_dict(self) -> dict:
        return {
            "visitor_id": self.visitor_id,
            "session_index": self.session_index,
            "session_start": self.session_start.isoformat(),
            "session_end": self.session_end.isoformat() if self.session_end else None,
            "zones_visited": self.zones_visited,
            "billing_reached": self.billing_reached,
            "purchase_completed": self.purchase_completed,
            "dwell_sec": round(self.dwell_sec, 1) if self.dwell_sec else None,
            "zone_dwell_ms": self.zone_dwell_ms,
            "reentry": self.reentry,
            "is_staff": self.is_staff,
            "entered_billing_queue": self.entered_billing_queue,
            "abandoned_billing": self.abandoned_billing,
        }


# ─── Session Engine ──────────────────────────────────────────────────────────

class SessionEngine:
    """
    Builds SessionRecord objects from raw events.

    Usage:
        engine = SessionEngine()
        sessions = engine.build(get_all_events())
        metrics  = engine.compute_metrics(sessions)

    Session construction algorithm:
      1. Group events by visitor_id, sort chronologically
      2. For each visitor, find ENTRY events → each marks a new session
      3. Subsequent events (ZONE_*, BILLING_*, EXIT) belong to the current session
      4. REENTRY event resets the current session (new session_index)
      5. EXIT closes the current session (sets session_end)
    """

    def build(self, events: List[IngestEvent]) -> List[SessionRecord]:
        """
        Build sessions from a flat list of events.
        Returns all sessions (completed and open), excluding staff.
        """
        # Group by visitor_id, sort by timestamp
        by_visitor: Dict[str, List[IngestEvent]] = defaultdict(list)
        for e in events:
            if not e.is_staff:
                by_visitor[e.visitor_id].append(e)

        all_sessions: List[SessionRecord] = []

        for visitor_id, visitor_events in by_visitor.items():
            visitor_events.sort(key=lambda e: _parse_ts(e.timestamp))
            sessions = self._build_visitor_sessions(visitor_id, visitor_events)
            all_sessions.extend(sessions)

        logger.debug(
            "SessionEngine.build: events=%d unique_visitors=%d sessions=%d",
            len(events), len(by_visitor), len(all_sessions),
        )
        return all_sessions

    def _build_visitor_sessions(
        self,
        visitor_id: str,
        events: List[IngestEvent],
    ) -> List[SessionRecord]:
        sessions: List[SessionRecord] = []
        current: Optional[SessionRecord] = None
        session_count = 0

        for e in events:
            ts = _parse_ts(e.timestamp)
            etype = e.event_type.upper()

            if etype in ("ENTRY", "REENTRY"):
                # Close any open session before starting a new one
                if current is not None and current.is_open:
                    current.session_end = ts  # implicit close at next ENTRY
                    sessions.append(current)

                current = SessionRecord(
                    visitor_id=visitor_id,
                    session_index=session_count,
                    session_start=ts,
                    reentry=(etype == "REENTRY" or session_count > 0),
                    confidence=e.confidence,
                )
                session_count += 1

            elif etype == "EXIT":
                if current is not None:
                    current.session_end = ts
                    sessions.append(current)
                    current = None
                # Orphan EXIT (no matching ENTRY) → ignored

            elif etype == "ZONE_ENTER" and current is not None:
                if e.zone_id:
                    current.add_zone(e.zone_id)

            elif etype in ("ZONE_EXIT", "ZONE_DWELL") and current is not None:
                if e.zone_id and e.dwell_ms:
                    current.add_dwell(e.zone_id, e.dwell_ms)

            elif etype == "BILLING_QUEUE_JOIN" and current is not None:
                current.entered_billing_queue = True
                current.billing_reached = True
                if e.zone_id:
                    current.add_zone(e.zone_id or "BILLING")

            elif etype == "BILLING_QUEUE_ABANDON" and current is not None:
                current.abandoned_billing = True

        # If current session is still open (no EXIT seen), keep it open
        if current is not None and current.is_open:
            sessions.append(current)

        return sessions

    # ── Metrics Computation ───────────────────────────────────────────────────

    def compute_metrics(
        self,
        sessions: List[SessionRecord],
        store_id: str = "STORE_BLR_002",
    ) -> dict:
        """
        Compute all real-time store metrics from sessions.
        Staff sessions are already excluded in build().
        """
        if not sessions:
            return self._empty_metrics(store_id)

        closed = [s for s in sessions if not s.is_open]
        open_  = [s for s in sessions if s.is_open]

        unique_visitors = len({s.visitor_id for s in sessions})
        reentries       = sum(1 for s in sessions if s.reentry)

        # Dwell time: only closed sessions with valid dwell
        dwell_values = [s.dwell_sec for s in closed if s.dwell_sec is not None]
        avg_dwell_sec = (sum(dwell_values) / len(dwell_values)) if dwell_values else 0.0

        # Zone-level avg dwell
        zone_dwell_totals: Dict[str, List[int]] = defaultdict(list)
        for s in closed:
            for zone, ms in s.zone_dwell_ms.items():
                zone_dwell_totals[zone].append(ms)
        avg_dwell_per_zone = {
            zone: round(sum(vals) / len(vals) / 1000, 1)
            for zone, vals in zone_dwell_totals.items()
        }

        # Conversion (set by POS engine)
        converted     = sum(1 for s in sessions if s.purchase_completed)
        billing_reached = sum(1 for s in sessions if s.billing_reached)
        conversion_rate = (converted / unique_visitors * 100) if unique_visitors else 0.0

        # Abandonment rate: entered billing queue but abandoned
        entered_queue = sum(1 for s in sessions if s.entered_billing_queue)
        abandoned     = sum(1 for s in sessions if s.abandoned_billing)
        abandonment_rate = (abandoned / entered_queue * 100) if entered_queue else 0.0

        return {
            "store_id": store_id,
            "unique_visitors": unique_visitors,
            "active_visitors": len(open_),
            "total_sessions": len(sessions),
            "reentries": reentries,
            "conversion_rate": round(conversion_rate, 2),
            "avg_dwell_sec": round(avg_dwell_sec, 1),
            "avg_dwell_per_zone": avg_dwell_per_zone,
            "billing_reached_count": billing_reached,
            "purchase_completed_count": converted,
            "abandonment_rate": round(abandonment_rate, 2),
        }

    @staticmethod
    def _empty_metrics(store_id: str) -> dict:
        return {
            "store_id": store_id,
            "unique_visitors": 0,
            "active_visitors": 0,
            "total_sessions": 0,
            "reentries": 0,
            "conversion_rate": 0.0,
            "avg_dwell_sec": 0.0,
            "avg_dwell_per_zone": {},
            "billing_reached_count": 0,
            "purchase_completed_count": 0,
            "abandonment_rate": 0.0,
        }


# ─── Singleton ────────────────────────────────────────────────────────────────
# Reuse one engine instance per process to avoid re-allocating on every request.
_session_engine = SessionEngine()


def get_session_engine() -> SessionEngine:
    return _session_engine

"""
tests/test_metrics.py
=====================
Integration tests for session engine and real metrics computation.

Covers:
  - Empty store (no events)
  - All staff (no customers counted)
  - Zero purchases
  - Re-entry (visitor counted once at top of funnel)
  - Normal visitor flow
"""

from __future__ import annotations

import time
from datetime import datetime, timezone, timedelta
from typing import List

import pytest

from app.services.session_engine import (
    SessionEngine,
    SessionRecord,
    clear_event_store,
    append_event,
    get_all_events,
)
from app.api.events import IngestEvent


# ─── Helpers ──────────────────────────────────────────────────────────────────

def make_ts(offset_sec: float = 0) -> str:
    t = datetime.now(timezone.utc) + timedelta(seconds=offset_sec)
    return t.isoformat().replace("+00:00", "Z")


def make_event(
    visitor_id: str,
    event_type: str,
    *,
    offset_sec: float = 0,
    zone_id: str = None,
    dwell_ms: int = None,
    is_staff: bool = False,
    confidence: float = 0.92,
) -> IngestEvent:
    import uuid
    return IngestEvent(
        event_id=str(uuid.uuid4()),
        store_id="STORE_BLR_002",
        camera_id="CAM_FLOOR_01",
        visitor_id=visitor_id,
        event_type=event_type,
        timestamp=make_ts(offset_sec),
        zone_id=zone_id,
        dwell_ms=dwell_ms,
        is_staff=is_staff,
        confidence=confidence,
    )


def build_session_for(
    visitor_id: str,
    zones: List[str] = None,
    dwell_ms_per_zone: int = 60_000,
    billing: bool = False,
    purchased: bool = False,
    is_staff: bool = False,
    reentry: bool = False,
    open_session: bool = False,
) -> List[IngestEvent]:
    events = [make_event(visitor_id, "ENTRY", is_staff=is_staff)]
    if reentry:
        events[0] = make_event(visitor_id, "REENTRY", is_staff=is_staff)

    offset = 10
    for zone in (zones or []):
        events.append(make_event(visitor_id, "ZONE_ENTER", offset_sec=offset, zone_id=zone))
        offset += dwell_ms_per_zone / 1000
        events.append(make_event(visitor_id, "ZONE_EXIT", offset_sec=offset,
                                  zone_id=zone, dwell_ms=dwell_ms_per_zone))

    if billing:
        events.append(make_event(visitor_id, "BILLING_QUEUE_JOIN",
                                  offset_sec=offset + 5, zone_id="BILLING"))

    if not open_session:
        events.append(make_event(visitor_id, "EXIT", offset_sec=offset + 30, is_staff=is_staff))

    return events


@pytest.fixture(autouse=True)
def clean_store():
    """Clear event store before each test."""
    clear_event_store()
    yield
    clear_event_store()


# ─── Tests: Empty Store ────────────────────────────────────────────────────────

class TestEmptyStore:

    def test_empty_returns_zero_unique_visitors(self):
        engine = SessionEngine()
        sessions = engine.build([])
        metrics = engine.compute_metrics(sessions)
        assert metrics["unique_visitors"] == 0

    def test_empty_returns_zero_conversion(self):
        engine = SessionEngine()
        sessions = engine.build([])
        metrics = engine.compute_metrics(sessions)
        assert metrics["conversion_rate"] == 0.0

    def test_empty_returns_zero_dwell(self):
        engine = SessionEngine()
        sessions = engine.build([])
        metrics = engine.compute_metrics(sessions)
        assert metrics["avg_dwell_sec"] == 0.0

    def test_empty_returns_zero_abandonment(self):
        engine = SessionEngine()
        sessions = engine.build([])
        metrics = engine.compute_metrics(sessions)
        assert metrics["abandonment_rate"] == 0.0


# ─── Tests: All Staff ─────────────────────────────────────────────────────────

class TestAllStaff:

    def test_staff_excluded_from_unique_visitors(self):
        engine = SessionEngine()
        # 3 staff visits
        events = []
        for i in range(3):
            events.extend(build_session_for(f"STAFF_{i:03d}", is_staff=True))

        sessions = engine.build(events)
        assert sessions == []   # all staff → no customer sessions

        metrics = engine.compute_metrics(sessions)
        assert metrics["unique_visitors"] == 0

    def test_staff_excluded_from_conversion(self):
        engine = SessionEngine()
        events = build_session_for("STAFF_001", billing=True, is_staff=True)
        sessions = engine.build(events)
        metrics = engine.compute_metrics(sessions)
        assert metrics["unique_visitors"] == 0
        assert metrics["conversion_rate"] == 0.0

    def test_mixed_staff_customers(self):
        engine = SessionEngine()
        events = []
        events.extend(build_session_for("CUST_001", zones=["SKINCARE"]))
        events.extend(build_session_for("CUST_002", zones=["MAKEUP"]))
        events.extend(build_session_for("STAFF_001", is_staff=True, billing=True))

        sessions = engine.build(events)
        metrics = engine.compute_metrics(sessions)

        assert metrics["unique_visitors"] == 2   # only customers
        assert len(sessions) == 2


# ─── Tests: Zero Purchases ────────────────────────────────────────────────────

class TestZeroPurchases:

    def test_billing_reached_but_no_purchase(self):
        engine = SessionEngine()
        events = []
        for i in range(5):
            events.extend(build_session_for(f"CUST_{i:03d}", zones=["SKINCARE"], billing=True))

        sessions = engine.build(events)
        metrics = engine.compute_metrics(sessions)

        # No POS data → 0 purchases
        assert metrics["purchase_completed_count"] == 0
        assert metrics["conversion_rate"] == 0.0
        assert metrics["billing_reached_count"] == 5

    def test_zones_without_billing(self):
        engine = SessionEngine()
        events = []
        events.extend(build_session_for("CUST_001", zones=["SKINCARE", "MAKEUP"]))
        events.extend(build_session_for("CUST_002", zones=["HAIRCARE"]))

        sessions = engine.build(events)
        metrics = engine.compute_metrics(sessions)

        assert metrics["billing_reached_count"] == 0
        assert metrics["purchase_completed_count"] == 0


# ─── Tests: Re-entry ──────────────────────────────────────────────────────────

class TestReentry:

    def test_reentry_creates_two_sessions_for_one_visitor(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", zones=["SKINCARE"])
        events += build_session_for("VIS_001", zones=["MAKEUP"], reentry=True)

        sessions = engine.build(events)
        vis_sessions = [s for s in sessions if s.visitor_id == "VIS_001"]
        assert len(vis_sessions) == 2

    def test_reentry_counted_as_one_unique_visitor(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", zones=["SKINCARE"])
        events += build_session_for("VIS_001", zones=["MAKEUP"], reentry=True)

        sessions = engine.build(events)
        metrics = engine.compute_metrics(sessions)
        assert metrics["unique_visitors"] == 1

    def test_reentry_flag_set_on_second_session(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", zones=["SKINCARE"])
        events += build_session_for("VIS_001", zones=["MAKEUP"], reentry=True)

        sessions = engine.build(events)
        sessions_sorted = sorted(sessions, key=lambda s: s.session_start)
        assert sessions_sorted[0].reentry is False or sessions_sorted[0].session_index == 0
        assert sessions_sorted[1].reentry is True

    def test_reentry_counted_in_reentries_metric(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", zones=["SKINCARE"])
        events += build_session_for("VIS_001", zones=["MAKEUP"], reentry=True)

        sessions = engine.build(events)
        metrics = engine.compute_metrics(sessions)
        assert metrics["reentries"] >= 1


# ─── Tests: Normal Flow ────────────────────────────────────────────────────────

class TestNormalFlow:

    def test_visitor_session_has_zones(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", zones=["SKINCARE", "MAKEUP", "BILLING"])

        sessions = engine.build(events)
        assert len(sessions) == 1
        s = sessions[0]
        assert "SKINCARE" in s.zones_visited
        assert "MAKEUP" in s.zones_visited

    def test_dwell_time_accumulated(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", zones=["SKINCARE"], dwell_ms_per_zone=120_000)

        sessions = engine.build(events)
        assert sessions[0].zone_dwell_ms.get("SKINCARE", 0) == 120_000

    def test_avg_dwell_per_zone(self):
        engine = SessionEngine()
        events = []
        events.extend(build_session_for("CUST_001", zones=["SKINCARE"], dwell_ms_per_zone=60_000))
        events.extend(build_session_for("CUST_002", zones=["SKINCARE"], dwell_ms_per_zone=120_000))

        sessions = engine.build(events)
        metrics = engine.compute_metrics(sessions)

        # Avg = (60_000 + 120_000) / 2 / 1000 = 90s
        assert metrics["avg_dwell_per_zone"].get("SKINCARE", 0) == pytest.approx(90.0, abs=1.0)

    def test_billing_reached_flag(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", billing=True)

        sessions = engine.build(events)
        assert sessions[0].billing_reached is True

    def test_open_session_detected(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", open_session=True)   # no EXIT event

        sessions = engine.build(events)
        assert sessions[0].is_open is True
        assert sessions[0].session_end is None

    def test_multiple_visitors_correct_count(self):
        engine = SessionEngine()
        events = []
        for i in range(10):
            events.extend(build_session_for(f"VIS_{i:03d}", zones=["SKINCARE"]))

        sessions = engine.build(events)
        metrics = engine.compute_metrics(sessions)
        assert metrics["unique_visitors"] == 10

    def test_purchase_completed_marks_converted(self):
        engine = SessionEngine()
        events = build_session_for("VIS_001", billing=True)
        sessions = engine.build(events)
        sessions[0].purchase_completed = True

        metrics = engine.compute_metrics(sessions)
        assert metrics["purchase_completed_count"] == 1
        assert metrics["conversion_rate"] == pytest.approx(100.0, abs=0.1)

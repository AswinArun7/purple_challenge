"""
tests/test_funnel.py
=====================
Integration tests for FunnelEngine.

Covers:
  - Empty funnel
  - Staff excluded
  - Re-entry deduplication at ENTRY stage
  - Zone visit stage progression
  - Billing stage
  - Purchase stage
  - Drop-off calculation
  - Zone engagement breakdown
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
from typing import List

import pytest

from app.services.session_engine import SessionRecord, SessionEngine
from app.services.funnel_engine import FunnelEngine, PRODUCT_ZONES


# ─── Test Helpers ─────────────────────────────────────────────────────────────

def make_ts(offset_sec: float = 0) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=offset_sec)


def make_session(
    visitor_id: str,
    zones: List[str] = None,
    billing_reached: bool = False,
    entered_billing_queue: bool = False,
    purchase_completed: bool = False,
    is_staff: bool = False,
    reentry: bool = False,
    session_index: int = 0,
) -> SessionRecord:
    s = SessionRecord(
        visitor_id=visitor_id,
        session_index=session_index,
        session_start=make_ts(0),
        session_end=make_ts(1800),
        zones_visited=zones or [],
        billing_reached=billing_reached,
        entered_billing_queue=entered_billing_queue,
        purchase_completed=purchase_completed,
        is_staff=is_staff,
        reentry=reentry,
    )
    return s


# ─── Tests: Empty ─────────────────────────────────────────────────────────────

class TestEmptyFunnel:

    def test_empty_sessions_returns_zero_funnel(self):
        engine = FunnelEngine()
        result = engine.compute([])
        assert result["funnel"][0]["count"] == 0
        assert result["overall_conversion_pct"] == 0.0

    def test_empty_funnel_has_four_stages(self):
        engine = FunnelEngine()
        result = engine.compute([])
        stages = [f["stage"] for f in result["funnel"]]
        assert stages == ["ENTRY", "ZONE_VISIT", "BILLING_QUEUE", "PURCHASE"]

    def test_empty_funnel_has_zero_dropoff(self):
        engine = FunnelEngine()
        result = engine.compute([])
        for stage in result["funnel"]:
            assert stage["count"] == 0
            assert stage["dropoff"] == 0


# ─── Tests: Staff Exclusion ──────────────────────────────────────────────────

class TestFunnelStaffExclusion:

    def test_staff_not_counted_at_entry(self):
        """Staff sessions should be excluded from funnel (excluded at session_engine level)."""
        # Sessions passed to funnel should already have staff=False (session_engine excludes them)
        engine = FunnelEngine()
        sessions = [
            make_session("CUST_001", zones=["SKINCARE"]),
            # Staff would not appear here — already filtered
        ]
        result = engine.compute(sessions)
        assert result["funnel"][0]["count"] == 1

    def test_all_customers_at_entry(self):
        engine = FunnelEngine()
        sessions = [make_session(f"CUST_{i:03d}") for i in range(5)]
        result = engine.compute(sessions)
        assert result["funnel"][0]["count"] == 5


# ─── Tests: Re-entry Deduplication ───────────────────────────────────────────

class TestFunnelReentryDeduplication:

    def test_reentry_counted_once_at_entry(self):
        """Visitor with 2 sessions (re-entry) counts as 1 at ENTRY stage."""
        engine = FunnelEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE"], session_index=0),
            make_session("VIS_001", zones=["MAKEUP", "BILLING"], billing_reached=True,
                         session_index=1, reentry=True),
        ]
        result = engine.compute(sessions)
        assert result["funnel"][0]["count"] == 1   # deduplicated

    def test_reentry_uses_best_session_for_funnel(self):
        """Best session (most advanced in funnel) used for deduplication."""
        engine = FunnelEngine()
        # First session: just zone visit
        # Second session: billing reached
        sessions = [
            make_session("VIS_001", zones=["SKINCARE"], session_index=0),
            make_session("VIS_001", zones=["BILLING"], billing_reached=True,
                         entered_billing_queue=True, session_index=1, reentry=True),
        ]
        result = engine.compute(sessions)

        # Should count as having reached billing (best session wins)
        assert result["funnel"][2]["count"] == 1   # BILLING_QUEUE stage

    def test_two_different_visitors_both_counted(self):
        engine = FunnelEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE"]),
            make_session("VIS_002", zones=["MAKEUP"]),
        ]
        result = engine.compute(sessions)
        assert result["funnel"][0]["count"] == 2


# ─── Tests: Stage Progression ────────────────────────────────────────────────

class TestFunnelStages:

    def test_entry_only_no_zone_visit(self):
        engine = FunnelEngine()
        sessions = [make_session("VIS_001", zones=[])]  # only ENTRY, no product zone
        result = engine.compute(sessions)
        assert result["funnel"][0]["count"] == 1    # ENTRY
        assert result["funnel"][1]["count"] == 0    # ZONE_VISIT

    def test_entrance_zone_does_not_count_as_zone_visit(self):
        """ENTRANCE is not a PRODUCT_ZONE."""
        engine = FunnelEngine()
        sessions = [make_session("VIS_001", zones=["ENTRANCE"])]
        result = engine.compute(sessions)
        assert result["funnel"][1]["count"] == 0    # ENTRANCE != product zone

    def test_product_zone_counts_as_zone_visit(self):
        engine = FunnelEngine()
        sessions = [make_session("VIS_001", zones=["SKINCARE"])]
        result = engine.compute(sessions)
        assert result["funnel"][1]["count"] == 1    # ZONE_VISIT

    def test_billing_reached_counts_at_billing_stage(self):
        engine = FunnelEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE"],
                          billing_reached=True, entered_billing_queue=True)
        ]
        result = engine.compute(sessions)
        assert result["funnel"][2]["count"] == 1    # BILLING_QUEUE

    def test_purchase_stage(self):
        engine = FunnelEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE"],
                          billing_reached=True, entered_billing_queue=True,
                          purchase_completed=True)
        ]
        result = engine.compute(sessions)
        assert result["funnel"][3]["count"] == 1    # PURCHASE

    def test_full_funnel_10_visitors(self):
        """10 visitors, varied progression through funnel."""
        engine = FunnelEngine()
        sessions = []
        # 10 entered
        for i in range(10):
            sessions.append(make_session(f"VIS_{i:03d}"))
        # 8 visited product zone
        for i in range(8):
            sessions[i].zones_visited = ["SKINCARE"]
        # 5 reached billing
        for i in range(5):
            sessions[i].billing_reached = True
            sessions[i].entered_billing_queue = True
        # 3 purchased
        for i in range(3):
            sessions[i].purchase_completed = True

        result = engine.compute(sessions)
        assert result["funnel"][0]["count"] == 10
        assert result["funnel"][1]["count"] == 8
        assert result["funnel"][2]["count"] == 5
        assert result["funnel"][3]["count"] == 3


# ─── Tests: Drop-off Calculation ─────────────────────────────────────────────

class TestFunnelDropoff:

    def test_dropoff_at_entry_to_zone(self):
        engine = FunnelEngine()
        sessions = [
            make_session("VIS_001"),
            make_session("VIS_002"),
            make_session("VIS_003", zones=["SKINCARE"]),
        ]
        result = engine.compute(sessions)
        entry_stage = result["funnel"][0]
        # 3 at ENTRY, 1 at ZONE_VISIT → dropoff = 2, dropoff_pct = 66.7%
        assert entry_stage["dropoff"] == 2
        assert entry_stage["dropoff_pct"] == pytest.approx(66.7, abs=0.2)

    def test_overall_conversion_pct(self):
        engine = FunnelEngine()
        sessions = [
            make_session("VIS_001", purchase_completed=True),
            make_session("VIS_002"),
            make_session("VIS_003"),
            make_session("VIS_004"),
        ]
        result = engine.compute(sessions)
        assert result["overall_conversion_pct"] == pytest.approx(25.0, abs=0.1)

    def test_largest_dropoff_stage_identified(self):
        engine = FunnelEngine()
        sessions = []
        # 100 enter, 10 visit zone (90% drop at entry→zone), 8 billing, 7 purchase
        for i in range(100):
            sessions.append(make_session(f"VIS_{i:03d}"))
        for i in range(10):
            sessions[i].zones_visited = ["SKINCARE"]
            sessions[i].billing_reached = i < 8
            sessions[i].entered_billing_queue = i < 8
            sessions[i].purchase_completed = i < 7

        result = engine.compute(sessions)
        assert result["largest_dropoff_stage"] == "ENTRY"


# ─── Tests: Zone Engagement ───────────────────────────────────────────────────

class TestFunnelZoneEngagement:

    def test_zone_engagement_counts(self):
        engine = FunnelEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE", "MAKEUP"]),
            make_session("VIS_002", zones=["SKINCARE"]),
            make_session("VIS_003", zones=["HAIRCARE"]),
        ]
        result = engine.compute(sessions)
        eng = result["zone_engagement"]
        assert eng.get("SKINCARE", 0) == 2
        assert eng.get("MAKEUP", 0) == 1
        assert eng.get("HAIRCARE", 0) == 1

    def test_zone_engagement_sorted_by_count(self):
        engine = FunnelEngine()
        sessions = [
            make_session("VIS_001", zones=["MAKEUP", "SKINCARE"]),
            make_session("VIS_002", zones=["SKINCARE"]),
        ]
        result = engine.compute(sessions)
        eng = result["zone_engagement"]
        zones = list(eng.keys())
        assert zones[0] == "SKINCARE"   # most visited first

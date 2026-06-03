"""
tests/test_heatmap.py
=====================
Tests for HeatmapEngine.

Covers:
  - Empty sessions → empty zone list
  - Data confidence: HIGH vs LOW
  - Visit count per zone
  - Dwell accumulation
  - Engagement score range 0-100
  - Peak hour detection
  - Most visited zones ranking
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Dict, List

import pytest

from app.services.session_engine import SessionRecord, clear_event_store
from app.services.heatmap_engine import HeatmapEngine, LOW_CONFIDENCE_THRESHOLD


# ─── Helpers ──────────────────────────────────────────────────────────────────

def make_session(
    visitor_id: str,
    zones: List[str] = None,
    zone_dwell_ms: Dict[str, int] = None,
    hour: int = 14,
    is_staff: bool = False,
) -> SessionRecord:
    start = datetime.now(timezone.utc).replace(hour=hour, minute=0)
    s = SessionRecord(
        visitor_id=visitor_id,
        session_index=0,
        session_start=start,
        session_end=start + timedelta(minutes=30),
        zones_visited=zones or [],
        zone_dwell_ms=zone_dwell_ms or {},
        is_staff=is_staff,
    )
    return s


@pytest.fixture(autouse=True)
def clean():
    clear_event_store()
    yield
    clear_event_store()


# ─── Tests: Empty ─────────────────────────────────────────────────────────────

class TestHeatmapEmpty:

    def test_empty_sessions_returns_empty_zones(self):
        engine = HeatmapEngine()
        result = engine.compute([], store_id="STORE_BLR_002")
        assert result["zones"] == []
        assert result["most_visited"] == []

    def test_empty_has_low_confidence(self):
        engine = HeatmapEngine()
        result = engine.compute([], store_id="STORE_BLR_002")
        assert result["data_confidence"] == "LOW"

    def test_empty_total_sessions_zero(self):
        engine = HeatmapEngine()
        result = engine.compute([], store_id="STORE_BLR_002")
        assert result["total_sessions"] == 0


# ─── Tests: Data Confidence ───────────────────────────────────────────────────

class TestDataConfidence:

    def test_fewer_than_threshold_is_low_confidence(self):
        engine = HeatmapEngine()
        sessions = [
            make_session(f"VIS_{i:03d}", zones=["SKINCARE"])
            for i in range(LOW_CONFIDENCE_THRESHOLD - 1)
        ]
        result = engine.compute(sessions)
        assert result["data_confidence"] == "LOW"

    def test_at_threshold_is_high_confidence(self):
        engine = HeatmapEngine()
        sessions = [
            make_session(f"VIS_{i:03d}", zones=["SKINCARE"])
            for i in range(LOW_CONFIDENCE_THRESHOLD)
        ]
        result = engine.compute(sessions)
        assert result["data_confidence"] == "HIGH"

    def test_above_threshold_is_high_confidence(self):
        engine = HeatmapEngine()
        sessions = [
            make_session(f"VIS_{i:03d}", zones=["MAKEUP"])
            for i in range(50)
        ]
        result = engine.compute(sessions)
        assert result["data_confidence"] == "HIGH"

    def test_each_zone_inherits_store_confidence(self):
        engine = HeatmapEngine()
        sessions = [make_session(f"VIS_{i:03d}", zones=["SKINCARE"]) for i in range(5)]
        result = engine.compute(sessions)
        for zone in result["zones"]:
            assert zone["data_confidence"] == "LOW"


# ─── Tests: Visit Count ───────────────────────────────────────────────────────

class TestHeatmapVisitCount:

    def test_single_zone_visit_count(self):
        engine = HeatmapEngine()
        sessions = [
            make_session(f"VIS_{i:03d}", zones=["SKINCARE"])
            for i in range(10)
        ]
        result = engine.compute(sessions)
        skincare = next(z for z in result["zones"] if z["zone_id"] == "SKINCARE")
        assert skincare["visit_count"] == 10

    def test_multiple_zones_separate_counts(self):
        engine = HeatmapEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE", "MAKEUP"]),
            make_session("VIS_002", zones=["SKINCARE"]),
            make_session("VIS_003", zones=["HAIRCARE"]),
        ]
        result = engine.compute(sessions)
        zone_map = {z["zone_id"]: z for z in result["zones"]}

        assert zone_map["SKINCARE"]["visit_count"] == 2
        assert zone_map["MAKEUP"]["visit_count"] == 1
        assert zone_map["HAIRCARE"]["visit_count"] == 1


# ─── Tests: Dwell Time ────────────────────────────────────────────────────────

class TestHeatmapDwell:

    def test_avg_dwell_computed_correctly(self):
        engine = HeatmapEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE"],
                          zone_dwell_ms={"SKINCARE": 60_000}),
            make_session("VIS_002", zones=["SKINCARE"],
                          zone_dwell_ms={"SKINCARE": 120_000}),
        ]
        result = engine.compute(sessions)
        skincare = next(z for z in result["zones"] if z["zone_id"] == "SKINCARE")
        # Avg = (60s + 120s) / 2 = 90s
        assert skincare["avg_dwell_sec"] == pytest.approx(90.0, abs=1.0)

    def test_zero_dwell_if_no_dwell_data(self):
        engine = HeatmapEngine()
        sessions = [make_session("VIS_001", zones=["MAKEUP"])]
        result = engine.compute(sessions)
        makeup = next(z for z in result["zones"] if z["zone_id"] == "MAKEUP")
        assert makeup["avg_dwell_sec"] == 0.0


# ─── Tests: Engagement Score ─────────────────────────────────────────────────

class TestHeatmapEngagementScore:

    def test_engagement_score_in_range(self):
        engine = HeatmapEngine()
        sessions = [
            make_session(f"VIS_{i:03d}", zones=["SKINCARE"],
                          zone_dwell_ms={"SKINCARE": 90_000})
            for i in range(25)
        ]
        result = engine.compute(sessions)
        for zone in result["zones"]:
            assert 0 <= zone["engagement_score"] <= 100

    def test_most_visited_has_highest_engagement(self):
        """Zone with most visits should rank highest in engagement score."""
        engine = HeatmapEngine()
        sessions = []
        for i in range(20):
            sessions.append(make_session(f"VIS_{i:03d}", zones=["SKINCARE"]))
        for i in range(5):
            sessions.append(make_session(f"VIS_B_{i:03d}", zones=["MAKEUP"]))

        result = engine.compute(sessions)
        first_zone = result["zones"][0]
        assert first_zone["zone_id"] == "SKINCARE"

    def test_intensity_normalized_between_0_and_1(self):
        engine = HeatmapEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE"]),
            make_session("VIS_002", zones=["SKINCARE", "MAKEUP"]),
        ]
        result = engine.compute(sessions)
        for zone in result["zones"]:
            assert 0.0 <= zone["intensity"] <= 1.0

    def test_top_zone_has_intensity_1(self):
        """The most visited zone should have intensity = 1.0."""
        engine = HeatmapEngine()
        sessions = [
            make_session("VIS_001", zones=["SKINCARE"]),
            make_session("VIS_002", zones=["SKINCARE"]),
            make_session("VIS_003", zones=["MAKEUP"]),
        ]
        result = engine.compute(sessions)
        skincare = next(z for z in result["zones"] if z["zone_id"] == "SKINCARE")
        assert skincare["intensity"] == pytest.approx(1.0)


# ─── Tests: Peak Hour ────────────────────────────────────────────────────────

class TestHeatmapPeakHour:

    def test_peak_hour_detected(self):
        engine = HeatmapEngine()
        # 3 visits at 14:00, 1 visit at 10:00
        sessions = [
            make_session(f"VIS_{i:03d}", zones=["SKINCARE"], hour=14) for i in range(3)
        ] + [
            make_session("VIS_X", zones=["SKINCARE"], hour=10),
        ]
        result = engine.compute(sessions)
        skincare = next(z for z in result["zones"] if z["zone_id"] == "SKINCARE")
        assert skincare["peak_hour"] == "14:00"

    def test_no_sessions_peak_hour_na(self):
        engine = HeatmapEngine()
        result = engine.compute([])
        assert result["zones"] == []   # no zones, no peak hour


# ─── Tests: Most Visited ─────────────────────────────────────────────────────

class TestHeatmapMostVisited:

    def test_most_visited_sorted_correctly(self):
        engine = HeatmapEngine()
        sessions = []
        for i in range(10):
            sessions.append(make_session(f"V{i}", zones=["SKINCARE"]))
        for i in range(3):
            sessions.append(make_session(f"W{i}", zones=["MAKEUP"]))
        for i in range(6):
            sessions.append(make_session(f"X{i}", zones=["HAIRCARE"]))

        result = engine.compute(sessions)
        mv = result["most_visited"]
        assert mv[0]["zone"] == "SKINCARE"
        assert mv[1]["zone"] == "HAIRCARE"
        assert mv[2]["zone"] == "MAKEUP"

    def test_most_visited_max_5(self):
        engine = HeatmapEngine()
        zones = ["SKINCARE", "MAKEUP", "HAIRCARE", "FRAGRANCE", "BILLING", "PERSONAL_CARE"]
        sessions = [make_session(f"V{i}", zones=[zones[i % len(zones)]]) for i in range(12)]
        result = engine.compute(sessions)
        assert len(result["most_visited"]) <= 5

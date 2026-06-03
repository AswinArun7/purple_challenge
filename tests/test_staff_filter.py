"""
tests/test_staff_filter.py
==========================
Tests for staff detection heuristics in pipeline/reid.py

Staff are identified by behavioral patterns:
  1. Long session duration (> 1 hour)
  2. High zone transition rate (> 15 transitions/hr)
  3. Repeated appearances across many sessions

All tests run without video or ML models.
"""

from __future__ import annotations

import time
import numpy as np
import pytest

from pipeline.reid import ReIDModule, VisitorSession
from pipeline.config import (
    STAFF_MIN_DURATION_SECONDS,
    STAFF_MIN_ZONE_TRANSITIONS_PER_HOUR,
    STAFF_REAPPEARANCE_COUNT,
)


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def reid() -> ReIDModule:
    return ReIDModule(
        similarity_threshold=0.75,
        reentry_window_sec=600,
    )


def pink_crop() -> np.ndarray:
    crop = np.zeros((128, 64, 3), dtype=np.uint8)
    crop[:, :] = (180, 50, 200)
    return crop


def simulate_long_session(reid: ReIDModule, track_id: int, duration_sec: float) -> str:
    """Create a session with a specific duration."""
    crop = pink_crop()
    t_start = time.time() - duration_sec
    visitor_id, _ = reid.assign_visitor(track_id, [crop], 5000.0, t_start)
    reid.on_track_exit(track_id, [crop], 5000.0, time.time())
    return visitor_id


def simulate_zone_heavy_session(reid: ReIDModule, track_id: int, n_transitions: int) -> str:
    """Create a session with many zone transitions in a short period."""
    crop = pink_crop()
    t_start = time.time() - 1800   # 30 minute session
    visitor_id, _ = reid.assign_visitor(track_id, [crop], 5000.0, t_start)

    zones = ["SKINCARE", "MAKEUP", "HAIRCARE", "FRAGRANCE", "BILLING", "PERSONAL_CARE"]
    for i in range(n_transitions):
        reid.on_zone_enter(track_id, zones[i % len(zones)])

    reid.on_track_exit(track_id, [crop], 5000.0, time.time())
    return visitor_id


# ─── Staff Detection Tests ────────────────────────────────────────────────────

class TestStaffFilter:

    def test_short_session_is_not_staff(self, reid):
        """Regular customer: 15-minute session → not staff."""
        visitor_id = simulate_long_session(reid, track_id=1, duration_sec=900)

        # Check gallery entry
        entry = reid._gallery.get(visitor_id)
        assert entry is not None
        assert entry.is_staff is False

    def test_long_session_flagged_as_staff(self, reid):
        """Session longer than STAFF_MIN_DURATION → staff."""
        duration = STAFF_MIN_DURATION_SECONDS + 600  # 1h 10min
        visitor_id = simulate_long_session(reid, track_id=1, duration_sec=duration)

        entry = reid._gallery.get(visitor_id)
        assert entry is not None
        assert entry.is_staff is True

    def test_high_transition_rate_flagged_as_staff(self, reid):
        """
        Many zone transitions in a short session → staff.
        STAFF_MIN_ZONE_TRANSITIONS_PER_HOUR transitions in 30 min = 2× rate.
        """
        # 30 transitions in 30 minutes = 60/hr (threshold is 15/hr)
        transitions = STAFF_MIN_ZONE_TRANSITIONS_PER_HOUR * 2
        visitor_id = simulate_zone_heavy_session(reid, track_id=1, n_transitions=transitions)

        entry = reid._gallery.get(visitor_id)
        assert entry is not None
        assert entry.is_staff is True

    def test_normal_transition_rate_not_staff(self, reid):
        """Moderate transitions → not staff."""
        # 5 transitions in 30 minutes = 10/hr (below 15/hr threshold)
        visitor_id = simulate_zone_heavy_session(reid, track_id=1, n_transitions=5)

        entry = reid._gallery.get(visitor_id)
        assert entry is not None
        assert entry.is_staff is False

    def test_repeated_sessions_flagged_as_staff(self, reid):
        """
        Person appearing across many sessions → staff.
        Requires re-entry matching to work.
        """
        crop = pink_crop()
        t = time.time()

        # Short sessions repeated many times
        visitor_id = None
        for i in range(STAFF_REAPPEARANCE_COUNT):
            vid, _ = reid.assign_visitor(
                track_id=100 + i,
                crops=[crop],
                bbox_area=5000.0,
                timestamp=t + i * 200,
            )
            if visitor_id is None:
                visitor_id = vid
            reid.on_track_exit(
                track_id=100 + i,
                crops=[crop],
                bbox_area=5000.0,
                timestamp=t + i * 200 + 60,
            )

        entry = reid._gallery.get(visitor_id)
        assert entry is not None
        assert entry.session_count >= STAFF_REAPPEARANCE_COUNT
        assert entry.is_staff is True

    def test_is_staff_returns_false_for_unknown_track(self, reid):
        assert reid.is_staff(track_id=9999) is False

    def test_is_staff_returns_false_for_customer(self, reid):
        crop = pink_crop()
        t = time.time()
        reid.assign_visitor(1, [crop], 5000.0, t)  # active session
        assert reid.is_staff(1) is False

    def test_staff_event_excluded_from_metrics(self):
        """
        Simulate that staff events have is_staff=True and can be filtered.
        This tests the contract: emit.py sets is_staff=True for known staff.
        """
        from pipeline.emit import make_entry_event
        staff_event = make_entry_event("VIS_STAFF_01", "CAM_01", is_staff=True)
        customer_event = make_entry_event("VIS_0042", "CAM_01", is_staff=False)

        events = [staff_event, customer_event]

        # Downstream should filter staff
        customer_events = [e for e in events if not e.is_staff]
        assert len(customer_events) == 1
        assert customer_events[0].visitor_id == "VIS_0042"

    def test_session_duration_tracked(self, reid):
        crop = pink_crop()
        t = time.time() - 300  # 5 minutes ago
        reid.assign_visitor(1, [crop], 5000.0, t)
        session = reid.get_session(1)
        assert session is not None
        assert session.duration_sec >= 290  # approximately 5 minutes

    def test_visitor_session_billing_flag(self, reid):
        crop = pink_crop()
        t = time.time()
        reid.assign_visitor(1, [crop], 5000.0, t)
        reid.on_zone_enter(1, "SKINCARE")
        reid.on_zone_enter(1, "BILLING")
        session = reid.get_session(1)
        assert session.billing_reached is True

    def test_visitor_session_no_billing(self, reid):
        crop = pink_crop()
        t = time.time()
        reid.assign_visitor(1, [crop], 5000.0, t)
        reid.on_zone_enter(1, "SKINCARE")
        reid.on_zone_enter(1, "MAKEUP")
        session = reid.get_session(1)
        assert session.billing_reached is False

    def test_reid_summary_counts_staff_correctly(self, reid):
        """Summary should correctly count staff vs customers."""
        from unittest.mock import patch

        crop = pink_crop()
        t = time.time()

        # Create two customers
        reid.assign_visitor(1, [crop], 5000.0, t)
        reid.assign_visitor(2, [crop], 5000.0, t)

        # Mark track 1 as staff
        reid._sessions[1].is_staff = True

        summary = reid.summary()
        assert summary["staff_active"] == 1
        assert summary["customer_active"] == 1

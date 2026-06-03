"""
tests/test_events.py
====================
Tests for pipeline/emit.py — EventEmitter, StoreEvent schema, API integration

Tests the canonical challenge event schema and HTTP emission with mocked API.
"""

from __future__ import annotations

import json
import uuid
from typing import List
from unittest.mock import MagicMock, patch

import pytest

from pipeline.emit import (
    StoreEvent,
    EventEmitter,
    EventType,
    build_event,
    make_entry_event,
    make_exit_event,
    make_zone_enter_event,
    make_zone_exit_event,
    make_zone_dwell_event,
    make_reentry_event,
    make_billing_join_event,
    make_billing_abandon_event,
)


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_event() -> StoreEvent:
    return build_event(
        event_type=EventType.ENTRY,
        visitor_id="VIS_0001",
        camera_id="CAM_ENTRY_01",
        confidence=0.91,
    )


@pytest.fixture
def emitter_with_mock_api() -> EventEmitter:
    emitter = EventEmitter(
        api_base_url="http://testserver",
        batch_size=5,
        flush_interval_sec=9999,  # disable time-based flush
    )
    return emitter


# ─── Schema Tests ─────────────────────────────────────────────────────────────

class TestEventSchema:

    def test_event_has_uuid_id(self, sample_event):
        assert sample_event.event_id != ""
        # Should be a valid UUID
        uuid.UUID(sample_event.event_id)

    def test_event_has_store_id(self, sample_event):
        assert sample_event.store_id == "STORE_BLR_002"

    def test_event_has_iso_timestamp(self, sample_event):
        from datetime import datetime, timezone
        ts = sample_event.timestamp.replace("Z", "+00:00")
        dt = datetime.fromisoformat(ts)
        assert dt.tzinfo is not None

    def test_event_serializes_to_dict(self, sample_event):
        d = sample_event.to_dict()
        assert isinstance(d, dict)
        assert "event_id" in d
        assert "visitor_id" in d
        assert "event_type" in d
        assert "timestamp" in d
        assert "confidence" in d
        assert "is_staff" in d
        assert "metadata" in d

    def test_entry_event_structure(self):
        e = make_entry_event(
            visitor_id="VIS_0042",
            camera_id="CAM_ENTRY_01",
            confidence=0.88,
        )
        assert e.event_type == EventType.ENTRY
        assert e.visitor_id == "VIS_0042"
        assert e.camera_id == "CAM_ENTRY_01"
        assert e.confidence == pytest.approx(0.88, abs=0.001)
        assert e.zone_id == "ENTRANCE"
        assert e.is_staff is False

    def test_exit_event_with_dwell(self):
        e = make_exit_event(
            visitor_id="VIS_0042",
            camera_id="CAM_ENTRY_01",
            dwell_ms=180000,
        )
        assert e.event_type == EventType.EXIT
        assert e.dwell_ms == 180000

    def test_zone_enter_event(self):
        e = make_zone_enter_event("VIS_0001", "CAM_FLOOR_01", "SKINCARE")
        assert e.event_type == EventType.ZONE_ENTER
        assert e.zone_id == "SKINCARE"

    def test_zone_exit_event_has_dwell(self):
        e = make_zone_exit_event("VIS_0001", "CAM_FLOOR_01", "MAKEUP", dwell_ms=45000)
        assert e.event_type == EventType.ZONE_EXIT
        assert e.dwell_ms == 45000

    def test_zone_dwell_event(self):
        e = make_zone_dwell_event("VIS_0001", "CAM_FLOOR_01", "HAIRCARE", dwell_ms=30000)
        assert e.event_type == EventType.ZONE_DWELL
        assert e.dwell_ms == 30000

    def test_reentry_event(self):
        e = make_reentry_event("VIS_0003", "CAM_ENTRY_01", confidence=0.82)
        assert e.event_type == EventType.REENTRY
        assert e.visitor_id == "VIS_0003"

    def test_billing_queue_join(self):
        e = make_billing_join_event("VIS_0005", "CAM_BILLING_01", queue_depth=4)
        assert e.event_type == EventType.BILLING_QUEUE_JOIN
        assert e.zone_id == "BILLING"
        assert e.metadata["queue_depth"] == 4

    def test_billing_queue_abandon(self):
        e = make_billing_abandon_event("VIS_0006", "CAM_BILLING_01", dwell_ms=25000, queue_depth=3)
        assert e.event_type == EventType.BILLING_QUEUE_ABANDON
        assert e.dwell_ms == 25000

    def test_each_event_has_unique_id(self):
        ids = {build_event("ENTRY", "VIS_0001", "CAM_01").event_id for _ in range(100)}
        assert len(ids) == 100

    def test_staff_event_flag(self):
        e = make_entry_event("VIS_STAFF_01", "CAM_01", is_staff=True)
        assert e.is_staff is True

    def test_all_event_types_buildable(self):
        types_and_builders = [
            make_entry_event("VIS_0001", "CAM_01"),
            make_exit_event("VIS_0001", "CAM_01"),
            make_zone_enter_event("VIS_0001", "CAM_01", "SKINCARE"),
            make_zone_exit_event("VIS_0001", "CAM_01", "SKINCARE"),
            make_zone_dwell_event("VIS_0001", "CAM_01", "SKINCARE", dwell_ms=30000),
            make_reentry_event("VIS_0001", "CAM_01"),
            make_billing_join_event("VIS_0001", "CAM_01", queue_depth=1),
            make_billing_abandon_event("VIS_0001", "CAM_01", dwell_ms=30000, queue_depth=0),
        ]
        event_types = {e.event_type for e in types_and_builders}
        expected = {
            "ENTRY", "EXIT", "ZONE_ENTER", "ZONE_EXIT", "ZONE_DWELL",
            "REENTRY", "BILLING_QUEUE_JOIN", "BILLING_QUEUE_ABANDON"
        }
        assert event_types == expected


# ─── Emitter Tests ────────────────────────────────────────────────────────────

class TestEventEmitter:

    @patch("pipeline.emit._make_session")
    def test_emit_buffers_event(self, MockSession):
        MockSession.return_value = MagicMock()
        emitter = EventEmitter(batch_size=100, flush_interval_sec=9999)
        event = make_entry_event("VIS_0001", "CAM_01")
        emitter.emit(event)
        assert emitter.stats()["buffer_size"] == 1

    @patch("pipeline.emit._make_session")
    def test_flush_on_batch_size(self, MockSession):
        mock_session = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_session.post.return_value = mock_resp
        MockSession.return_value = mock_session

        emitter = EventEmitter(batch_size=3, flush_interval_sec=9999)

        # 3 events should trigger auto-flush
        for i in range(3):
            emitter.emit(make_entry_event(f"VIS_{i:04d}", "CAM_01"))

        mock_session.post.assert_called_once()
        assert emitter.stats()["total_emitted"] == 3

    @patch("pipeline.emit._make_session")
    def test_idempotency_duplicate_skipped(self, MockSession):
        MockSession.return_value = MagicMock()
        emitter = EventEmitter(batch_size=100, flush_interval_sec=9999)

        event = make_entry_event("VIS_0001", "CAM_01")
        emitter.emit(event)
        # Manually add to sent_ids to simulate already sent
        emitter._sent_ids.add(event.event_id)
        # Re-emit same event
        emitter.emit(event)

        # Buffer should only have 1 copy
        assert emitter.stats()["buffer_size"] == 1

    @patch("pipeline.emit._make_session")
    def test_offline_fallback_on_api_failure(self, MockSession, tmp_path):
        mock_session = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_session.post.return_value = mock_resp
        MockSession.return_value = mock_session

        offline = str(tmp_path / "offline_events.jsonl")
        emitter = EventEmitter(
            batch_size=2,
            flush_interval_sec=9999,
            offline_fallback_path=offline,
        )

        emitter.emit(make_entry_event("VIS_0001", "CAM_01"))
        emitter.emit(make_exit_event("VIS_0001", "CAM_01"))

        # Check offline file was created
        with open(offline) as f:
            lines = f.readlines()
        assert len(lines) == 2
        data = json.loads(lines[0])
        assert "event_id" in data

    @patch("pipeline.emit._make_session")
    def test_emit_many(self, MockSession):
        MockSession.return_value = MagicMock()
        emitter = EventEmitter(batch_size=100, flush_interval_sec=9999)
        events = [make_zone_dwell_event(f"VIS_{i:04d}", "CAM_01", "SKINCARE", 30000) for i in range(5)]
        emitter.emit_many(events)
        assert emitter.stats()["buffer_size"] == 5

    @patch("pipeline.emit._make_session")
    def test_stats_structure(self, MockSession):
        MockSession.return_value = MagicMock()
        emitter = EventEmitter(batch_size=100, flush_interval_sec=9999)
        stats = emitter.stats()
        assert "buffer_size" in stats
        assert "total_emitted" in stats
        assert "total_failed" in stats
        assert "api_url" in stats

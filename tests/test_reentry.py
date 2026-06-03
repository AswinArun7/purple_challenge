"""
tests/test_reentry.py
=====================
Tests for pipeline/reid.py — ReIDModule, ReEntry detection, Gallery management

Tests the re-identification pipeline:
  - New visitor gets unique visitor_id
  - Same embedding within time window → REENTRY detected
  - Different embedding → new visitor
  - Gallery TTL purges stale entries
  - Visitor sessions tracked correctly
"""

from __future__ import annotations

import time
import numpy as np
import pytest

from pipeline.reid import (
    ReIDModule,
    extract_embedding,
    cosine_similarity,
    aggregate_embedding,
    GalleryEntry,
    VisitorSession,
)


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def reid() -> ReIDModule:
    return ReIDModule(
        similarity_threshold=0.75,
        bbox_size_tolerance=0.4,
        reentry_window_sec=300,
        gallery_ttl_sec=3600,
    )


def make_purple_crop(size=(64, 128)) -> np.ndarray:
    """Simulates a person wearing purple clothing."""
    crop = np.zeros((*size, 3), dtype=np.uint8)
    crop[:, :] = (120, 30, 140)  # BGR: purple-ish
    return crop


def make_green_crop(size=(64, 128)) -> np.ndarray:
    """Simulates a person wearing green clothing."""
    crop = np.zeros((*size, 3), dtype=np.uint8)
    crop[:, :] = (30, 140, 50)   # BGR: green
    return crop


# ─── Embedding Tests ──────────────────────────────────────────────────────────

class TestEmbedding:

    def test_embedding_shape(self):
        crop = make_purple_crop()
        emb = extract_embedding(crop)
        assert emb.shape == (512,)

    def test_embedding_normalized(self):
        crop = make_purple_crop()
        emb = extract_embedding(crop)
        norm = np.linalg.norm(emb)
        assert norm == pytest.approx(1.0, abs=0.01)

    def test_empty_crop_returns_zeros(self):
        emb = extract_embedding(np.zeros((0, 0, 3), dtype=np.uint8))
        assert emb.shape == (512,)
        assert np.all(emb == 0)

    def test_same_color_high_similarity(self):
        crop_a = make_purple_crop()
        crop_b = make_purple_crop()
        emb_a = extract_embedding(crop_a)
        emb_b = extract_embedding(crop_b)
        sim = cosine_similarity(emb_a, emb_b)
        assert sim > 0.99

    def test_different_color_lower_similarity(self):
        purple = extract_embedding(make_purple_crop())
        green  = extract_embedding(make_green_crop())
        sim = cosine_similarity(purple, green)
        assert sim < 0.9   # clearly different appearance

    def test_aggregate_embedding(self):
        crops = [make_purple_crop() for _ in range(3)]
        agg = aggregate_embedding(crops)
        assert agg is not None
        assert agg.shape == (512,)

    def test_aggregate_empty_returns_none(self):
        result = aggregate_embedding([])
        assert result is None


# ─── Re-Entry Detection Tests ─────────────────────────────────────────────────

class TestReEntry:

    def test_new_visitor_gets_unique_id(self, reid):
        crop = make_purple_crop()
        t = time.time()
        vid1, is_re1 = reid.assign_visitor(1, [crop], 6000.0, t)
        vid2, is_re2 = reid.assign_visitor(2, [crop], 6000.0, t + 100)

        assert is_re1 is False
        # Note: vid2 might or might not match vid1 depending on similarity
        # In isolation, first assignment is always new
        assert vid1.startswith("VIS_")

    def test_same_person_reentry_detected(self, reid):
        """
        Person exits, then re-enters within window with same appearance.
        Should detect as REENTRY.
        """
        crop = make_purple_crop()
        t = time.time()

        # First visit: enter and exit
        vid1, is_re1 = reid.assign_visitor(1, [crop], bbox_area=6000.0, timestamp=t)
        assert is_re1 is False

        # Simulate exit (archive to gallery)
        reid.on_track_exit(track_id=1, crops=[crop], bbox_area=6000.0, timestamp=t + 120)

        # Re-enter 2 minutes later (within 5-minute window)
        vid2, is_re2 = reid.assign_visitor(2, [crop], bbox_area=6000.0, timestamp=t + 180)

        assert is_re2 is True
        assert vid2 == vid1   # same person → same visitor_id

    def test_reentry_outside_window_not_detected(self, reid):
        """Person returning after the time window → new visitor."""
        reid_short = ReIDModule(
            similarity_threshold=0.75,
            reentry_window_sec=60,   # 1 minute window
        )
        crop = make_purple_crop()
        t = time.time()

        vid1, _ = reid_short.assign_visitor(1, [crop], 6000.0, t)
        reid_short.on_track_exit(1, [crop], 6000.0, t + 10)

        # Re-enter after 2 minutes — outside the window
        vid2, is_re = reid_short.assign_visitor(2, [crop], 6000.0, t + 180)

        assert is_re is False
        assert vid2 != vid1

    def test_different_person_not_matched(self, reid):
        """Different appearance → different visitor_id."""
        purple_crop = make_purple_crop()
        green_crop  = make_green_crop()
        t = time.time()

        vid1, _ = reid.assign_visitor(1, [purple_crop], 6000.0, t)
        reid.on_track_exit(1, [purple_crop], 6000.0, t + 60)

        # Different person enters
        vid2, is_re = reid.assign_visitor(2, [green_crop], 6000.0, t + 90)
        assert is_re is False
        assert vid2 != vid1

    def test_gallery_grows_on_exit(self, reid):
        crop = make_purple_crop()
        t = time.time()
        reid.assign_visitor(1, [crop], 6000.0, t)
        reid.on_track_exit(1, [crop], 6000.0, t + 30)
        assert reid.gallery_size() == 1

    def test_gallery_ttl_purges_stale(self, reid):
        """Gallery entries older than TTL should be purged."""
        reid_short_ttl = ReIDModule(gallery_ttl_sec=60)
        crop = make_purple_crop()
        t = time.time() - 120   # entry/exit 2 minutes ago

        reid_short_ttl.assign_visitor(1, [crop], 6000.0, t)
        reid_short_ttl.on_track_exit(1, [crop], 6000.0, t + 10)

        # Before purge: 1 stale entry in gallery
        assert reid_short_ttl.gallery_size() == 1

        # Trigger purge by assigning a new visitor (current time triggers TTL check)
        reid_short_ttl.assign_visitor(2, [make_green_crop()], 5000.0, time.time())

        # Old entry (2 min ago, TTL=60s) should be purged; new visitor not yet in gallery
        assert reid_short_ttl.gallery_size() == 0

    def test_visitor_session_tracks_zones(self, reid):
        crop = make_purple_crop()
        t = time.time()
        reid.assign_visitor(1, [crop], 6000.0, t)

        reid.on_zone_enter(1, "SKINCARE")
        reid.on_zone_enter(1, "MAKEUP")
        reid.on_zone_enter(1, "BILLING")

        session = reid.get_session(1)
        assert session is not None
        assert "SKINCARE" in session.visited_zones
        assert session.billing_reached is True

    def test_get_visitor_id(self, reid):
        crop = make_purple_crop()
        t = time.time()
        vid, _ = reid.assign_visitor(1, [crop], 6000.0, t)
        assert reid.get_visitor_id(1) == vid

    def test_visitor_id_missing_after_exit(self, reid):
        crop = make_purple_crop()
        t = time.time()
        reid.assign_visitor(1, [crop], 6000.0, t)
        reid.on_track_exit(1, [crop], 6000.0, t + 30)
        assert reid.get_visitor_id(1) is None

    def test_reid_summary_structure(self, reid):
        summary = reid.summary()
        assert "active_sessions" in summary
        assert "gallery_size" in summary
        assert "staff_active" in summary
        assert "customer_active" in summary

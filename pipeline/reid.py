"""
pipeline/reid.py
================
Lightweight Re-Identification Module

Strategy (no expensive research models required):
  1. Appearance embedding — HSV color histogram from person crop (fast, robust)
  2. Bounding box size similarity — same person ≈ same physical size in same area
  3. Trajectory heuristics — entry direction and entry zone consistency

Re-entry detection:
  When a track goes DEAD, its embedding is stored in a gallery with a TTL.
  When a new track is CONFIRMED, it is compared against the gallery.
  If similarity > threshold AND within REENTRY_WINDOW_SECONDS → REENTRY event.

Staff detection (heuristic — no labels required):
  A visitor_id is flagged as staff if any of:
    - Total session duration exceeds STAFF_MIN_DURATION_SECONDS (1h)
    - Zone transitions per hour exceeds STAFF_MIN_ZONE_TRANSITIONS_PER_HOUR (15)
    - ReID matches across >= STAFF_REAPPEARANCE_COUNT separate sessions

Design rationale:
  Using color histograms instead of deep ReID models (OSNet, BoT-SORT, etc.)
  because they are:
    - 10-100x faster (no GPU needed)
    - Sufficient for a 1-day challenge timeframe
    - Good enough within a controlled store environment (stable lighting)
  Deep ReID can be swapped in by replacing `extract_embedding()`.
"""

from __future__ import annotations

import hashlib
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from pipeline.config import (
    REID_SIMILARITY_THRESHOLD,
    REID_BBOX_SIZE_TOLERANCE,
    REENTRY_WINDOW_SECONDS,
    REID_GALLERY_TTL_SECONDS,
    STAFF_MIN_DURATION_SECONDS,
    STAFF_MIN_ZONE_TRANSITIONS_PER_HOUR,
    STAFF_REAPPEARANCE_COUNT,
    VISITOR_ID_PREFIX,
)

logger = logging.getLogger(__name__)


# ─── Appearance Embedding ─────────────────────────────────────────────────────

def extract_embedding(crop: np.ndarray) -> np.ndarray:
    """
    Extract a lightweight appearance embedding from a person crop.

    Uses a combined HSV + L*a*b* color histogram.
    - HSV captures hue/saturation well (clothing color)
    - Lab captures lightness-independent color
    - Result: 512-dim normalized float32 vector

    To upgrade to deep ReID:
        from torchreid.utils import FeatureExtractor
        extractor = FeatureExtractor(model_name='osnet_x0_25', ...)
        return extractor(crop)  # same interface, better accuracy
    """
    if crop is None or crop.size == 0:
        return np.zeros(512, dtype=np.float32)

    # Resize to fixed size for consistent histogram
    crop_resized = cv2.resize(crop, (64, 128))

    # HSV histogram (8 × 8 × 4 = 256 bins)
    hsv = cv2.cvtColor(crop_resized, cv2.COLOR_BGR2HSV)
    hist_hsv = cv2.calcHist(
        [hsv], [0, 1, 2], None,
        [8, 8, 4],
        [0, 180, 0, 256, 0, 256],
    )
    hist_hsv = cv2.normalize(hist_hsv, hist_hsv).flatten()

    # L*a*b histogram (8 × 8 × 8 = 512 bins — take first 256)
    lab = cv2.cvtColor(crop_resized, cv2.COLOR_BGR2Lab)
    hist_lab = cv2.calcHist(
        [lab], [0, 1, 2], None,
        [8, 8, 4],
        [0, 256, 0, 256, 0, 256],
    )
    hist_lab = cv2.normalize(hist_lab, hist_lab).flatten()

    combined = np.concatenate([hist_hsv, hist_lab]).astype(np.float32)
    norm = np.linalg.norm(combined)
    return combined / (norm + 1e-8)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Returns cosine similarity ∈ [0, 1]."""
    if a is None or b is None:
        return 0.0
    dot = float(np.dot(a, b))
    return max(0.0, min(1.0, dot))    # embeddings are already normalized


def aggregate_embedding(crops: List[np.ndarray]) -> Optional[np.ndarray]:
    """Average embedding over multiple crops for stability."""
    if not crops:
        return None
    embeddings = [extract_embedding(c) for c in crops if c is not None and c.size > 0]
    if not embeddings:
        return None
    return np.mean(embeddings, axis=0)


# ─── Gallery Entry ─────────────────────────────────────────────────────────────

@dataclass
class GalleryEntry:
    visitor_id: str
    embedding: np.ndarray
    bbox_area: float                 # representative area for size check
    exit_ts: float                   # when this person left
    entry_zone: Optional[str]        # which zone they entered from
    session_count: int = 1           # how many sessions this visitor has had
    total_duration_sec: float = 0.0  # cumulative duration across sessions
    zone_transitions: int = 0        # total zone transitions across sessions
    is_staff: bool = False


# ─── Visitor Session ──────────────────────────────────────────────────────────

@dataclass
class VisitorSession:
    visitor_id: str
    track_id: int
    session_start: float
    session_end: Optional[float] = None
    visited_zones: List[str] = field(default_factory=list)
    zone_transition_count: int = 0
    billing_reached: bool = False
    is_staff: bool = False

    @property
    def duration_sec(self) -> float:
        end = self.session_end or time.time()
        return end - self.session_start

    def enter_zone(self, zone: str) -> None:
        if not self.visited_zones or self.visited_zones[-1] != zone:
            self.visited_zones.append(zone)
            self.zone_transition_count += 1
        if zone == "BILLING":
            self.billing_reached = True

    def to_dict(self) -> dict:
        return {
            "visitor_id": self.visitor_id,
            "session_start": self.session_start,
            "session_end": self.session_end,
            "visited_zones": self.visited_zones,
            "billing_reached": self.billing_reached,
            "duration_sec": round(self.duration_sec, 2),
            "zone_transitions": self.zone_transition_count,
            "is_staff": self.is_staff,
        }


# ─── ReID Module ──────────────────────────────────────────────────────────────

class ReIDModule:
    """
    Lightweight re-identification and visitor session manager.

    Responsibilities:
      - Assign stable visitor_ids to confirmed tracks
      - Detect re-entries (same person returning within window)
      - Flag staff based on behavioral heuristics
      - Maintain gallery for future matching
    """

    def __init__(
        self,
        similarity_threshold: float = REID_SIMILARITY_THRESHOLD,
        bbox_size_tolerance: float = REID_BBOX_SIZE_TOLERANCE,
        reentry_window_sec: int = REENTRY_WINDOW_SECONDS,
        gallery_ttl_sec: int = REID_GALLERY_TTL_SECONDS,
    ):
        self.similarity_threshold = similarity_threshold
        self.bbox_size_tolerance = bbox_size_tolerance
        self.reentry_window_sec = reentry_window_sec
        self.gallery_ttl_sec = gallery_ttl_sec

        # gallery: visitor_id → GalleryEntry (for exited visitors)
        self._gallery: Dict[str, GalleryEntry] = {}

        # active sessions: track_id → VisitorSession
        self._sessions: Dict[int, VisitorSession] = {}

        # track_id → visitor_id for currently active tracks
        self._active_ids: Dict[int, str] = {}

        self._visitor_counter = 0

    # ── Visitor ID Generation ──────────────────────────────────────────────────

    def _new_visitor_id(self) -> str:
        self._visitor_counter += 1
        return f"{VISITOR_ID_PREFIX}_{self._visitor_counter:04d}"

    # ── Core: Assign or Match Visitor ─────────────────────────────────────────

    def assign_visitor(
        self,
        track_id: int,
        crops: List[np.ndarray],
        bbox_area: float,
        timestamp: float,
        entry_zone: Optional[str] = None,
    ) -> Tuple[str, bool]:
        """
        Assign a visitor_id to a newly confirmed track.

        Returns:
            (visitor_id, is_reentry)
        """
        self._purge_stale_gallery(timestamp)

        embedding = aggregate_embedding(crops)
        if embedding is None:
            embedding = np.zeros(512, dtype=np.float32)

        # Try to match against gallery
        matched_entry, sim_score = self._match_gallery(
            embedding, bbox_area, timestamp
        )

        if matched_entry is not None:
            # Re-entry detected
            visitor_id = matched_entry.visitor_id
            matched_entry.session_count += 1
            is_reentry = True
            logger.info(
                "Re-entry: visitor=%s track=%d sim=%.3f",
                visitor_id, track_id, sim_score,
            )
        else:
            visitor_id = self._new_visitor_id()
            is_reentry = False
            logger.debug(
                "New visitor: %s → track=%d", visitor_id, track_id
            )

        # Create session
        session = VisitorSession(
            visitor_id=visitor_id,
            track_id=track_id,
            session_start=timestamp,
        )
        self._sessions[track_id] = session
        self._active_ids[track_id] = visitor_id

        return visitor_id, is_reentry

    def _match_gallery(
        self,
        embedding: np.ndarray,
        bbox_area: float,
        timestamp: float,
    ) -> Tuple[Optional[GalleryEntry], float]:
        """
        Search gallery for a matching visitor.

        Matching criteria (all must pass):
          1. Embedding cosine similarity >= threshold
          2. Bbox area ratio within tolerance (same person ≈ similar size)
          3. Within re-entry time window
        """
        best_entry: Optional[GalleryEntry] = None
        best_sim: float = 0.0

        for entry in self._gallery.values():
            # Time window check
            elapsed = timestamp - entry.exit_ts
            if elapsed > self.reentry_window_sec:
                continue

            # Bbox area similarity check
            if entry.bbox_area > 0:
                area_ratio = abs(bbox_area - entry.bbox_area) / max(entry.bbox_area, bbox_area)
                if area_ratio > self.bbox_size_tolerance:
                    continue

            # Embedding similarity
            sim = cosine_similarity(embedding, entry.embedding)
            if sim >= self.similarity_threshold and sim > best_sim:
                best_sim = sim
                best_entry = entry

        return best_entry, best_sim

    # ── Track Exit Handling ───────────────────────────────────────────────────

    def on_track_exit(
        self,
        track_id: int,
        crops: List[np.ndarray],
        bbox_area: float,
        timestamp: float,
    ) -> Optional[VisitorSession]:
        """
        Called when a track becomes DEAD.
        Archives the visitor to gallery for future re-ID.
        Returns the completed VisitorSession (for EXIT event).
        """
        session = self._sessions.pop(track_id, None)
        visitor_id = self._active_ids.pop(track_id, None)

        if session is None or visitor_id is None:
            return None

        session.session_end = timestamp

        # Update staff status based on accumulated behavior
        self._evaluate_staff(session)

        embedding = aggregate_embedding(crops)
        if embedding is None:
            embedding = np.zeros(512, dtype=np.float32)

        # Upsert gallery entry
        if visitor_id in self._gallery:
            old = self._gallery[visitor_id]
            old.embedding = (old.embedding + embedding) / 2   # running average
            old.exit_ts = timestamp
            old.total_duration_sec += session.duration_sec
            old.zone_transitions += session.zone_transition_count
            old.is_staff = session.is_staff
            self._evaluate_staff_gallery(old)
        else:
            self._gallery[visitor_id] = GalleryEntry(
                visitor_id=visitor_id,
                embedding=embedding,
                bbox_area=bbox_area,
                exit_ts=timestamp,
                entry_zone=session.visited_zones[0] if session.visited_zones else None,
                session_count=1,
                total_duration_sec=session.duration_sec,
                zone_transitions=session.zone_transition_count,
                is_staff=session.is_staff,
            )

        logger.debug(
            "Track %d archived: visitor=%s duration=%.1fs staff=%s",
            track_id, visitor_id, session.duration_sec, session.is_staff,
        )
        return session

    # ── Zone Tracking ─────────────────────────────────────────────────────────

    def on_zone_enter(self, track_id: int, zone: str) -> None:
        session = self._sessions.get(track_id)
        if session:
            session.enter_zone(zone)

    def get_session(self, track_id: int) -> Optional[VisitorSession]:
        return self._sessions.get(track_id)

    def get_visitor_id(self, track_id: int) -> Optional[str]:
        return self._active_ids.get(track_id)

    # ── Staff Detection ───────────────────────────────────────────────────────

    def _evaluate_staff(self, session: VisitorSession) -> None:
        """
        Heuristic staff detection based on current session.
        Flags session.is_staff = True if criteria met.
        """
        # Rule 1: very long session duration
        if session.duration_sec >= STAFF_MIN_DURATION_SECONDS:
            session.is_staff = True
            logger.info("Staff detected (duration): %s", session.visitor_id)
            return

        # Rule 2: very high zone transition rate
        hrs = max(session.duration_sec / 3600, 1 / 60)
        transitions_per_hour = session.zone_transition_count / hrs
        if transitions_per_hour >= STAFF_MIN_ZONE_TRANSITIONS_PER_HOUR:
            session.is_staff = True
            logger.info("Staff detected (transitions): %s", session.visitor_id)
            return

    def _evaluate_staff_gallery(self, entry: GalleryEntry) -> None:
        """
        Heuristic staff detection based on accumulated gallery data.
        A person with many repeated sessions is likely staff.
        """
        if entry.session_count >= STAFF_REAPPEARANCE_COUNT:
            entry.is_staff = True
            logger.info("Staff detected (reappearance): %s", entry.visitor_id)
        hrs = max(entry.total_duration_sec / 3600, 1 / 60)
        tph = entry.zone_transitions / hrs
        if tph >= STAFF_MIN_ZONE_TRANSITIONS_PER_HOUR:
            entry.is_staff = True

    def is_staff(self, track_id: int) -> bool:
        session = self._sessions.get(track_id)
        if session:
            return session.is_staff
        vid = self._active_ids.get(track_id)
        if vid and vid in self._gallery:
            return self._gallery[vid].is_staff
        return False

    # ── Gallery Maintenance ────────────────────────────────────────────────────

    def _purge_stale_gallery(self, now: float) -> None:
        """Remove gallery entries older than TTL."""
        stale = [
            vid for vid, e in self._gallery.items()
            if now - e.exit_ts > self.gallery_ttl_sec
        ]
        for vid in stale:
            del self._gallery[vid]
        if stale:
            logger.debug("Purged %d stale gallery entries", len(stale))

    def gallery_size(self) -> int:
        return len(self._gallery)

    def active_session_count(self) -> int:
        return len(self._sessions)

    def summary(self) -> dict:
        sessions = list(self._sessions.values())
        return {
            "active_sessions": len(sessions),
            "gallery_size": self.gallery_size(),
            "staff_active": sum(1 for s in sessions if s.is_staff),
            "customer_active": sum(1 for s in sessions if not s.is_staff),
        }

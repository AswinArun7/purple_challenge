"""
pipeline/tracker.py
===================
ByteTrack Wrapper with Full Track Lifecycle Management

Wraps the ultralytics ByteTrack integration and adds:
  - Track state machine: TENTATIVE → CONFIRMED → LOST → DEAD
  - Per-track metadata (visitor_id, first/last seen timestamps)
  - Lost track recovery (same track_id re-used if seen again within MAX_AGE)
  - Occlusion handling via track hold (keep state even if not detected)
  - Clean API for downstream zone engine and re-ID

Design:
  ByteTrack assigns stable integer track IDs.
  We maintain a TrackRegistry that stores additional state per track_id.
  When a track is lost (not seen for > max_age frames), it moves to LOST.
  If the underlying tracker recovers it (same track_id), it returns to CONFIRMED.
  After max_age without recovery → DEAD → triggers EXIT event.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Set, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class TrackState(str, Enum):
    TENTATIVE = "tentative"     # < min_hits — not yet emitted as ENTRY
    CONFIRMED = "confirmed"     # stable track, emitted ENTRY
    LOST      = "lost"          # not seen recently, may recover
    DEAD      = "dead"          # exceeded max_age → emit EXIT


@dataclass
class TrackInfo:
    """
    Complete state for one tracked person across frames.
    """
    track_id: int
    state: TrackState = TrackState.TENTATIVE

    # Bounding box (pixel coords, xyxy)
    bbox: Tuple[float, float, float, float] = (0, 0, 0, 0)
    prev_bbox: Tuple[float, float, float, float] = (0, 0, 0, 0)

    # Timestamps (UNIX epoch)
    first_seen_ts: float = field(default_factory=time.time)
    last_seen_ts:  float = field(default_factory=time.time)
    confirmed_ts:  Optional[float] = None
    dead_ts:       Optional[float] = None

    # Frame counters
    first_seen_frame: int = 0
    last_seen_frame:  int = 0
    hit_count:        int = 0          # consecutive confirmed frames
    lost_count:       int = 0          # consecutive lost frames

    # Identity (assigned by ReID module after TENTATIVE→CONFIRMED)
    visitor_id: Optional[str] = None

    # Velocity (pixels/frame) — used for direction-aware line crossing
    velocity: Tuple[float, float] = (0.0, 0.0)

    # Appearance history for ReID (small BGR crops as bytes, kept last N)
    appearance_crops: List[np.ndarray] = field(default_factory=list)
    MAX_CROPS: int = field(default=5, init=False, repr=False)

    # Zone tracking
    current_zone: Optional[str] = None

    # Staff flag (set by ReID/staff detector)
    is_staff: bool = False

    @property
    def center(self) -> Tuple[float, float]:
        return (
            (self.bbox[0] + self.bbox[2]) / 2,
            (self.bbox[1] + self.bbox[3]) / 2,
        )

    @property
    def area(self) -> float:
        return (self.bbox[2] - self.bbox[0]) * (self.bbox[3] - self.bbox[1])

    @property
    def duration_sec(self) -> float:
        return self.last_seen_ts - self.first_seen_ts

    def update_velocity(self) -> None:
        """Compute velocity from prev→current center."""
        if self.prev_bbox == (0, 0, 0, 0):
            return
        cx_prev = (self.prev_bbox[0] + self.prev_bbox[2]) / 2
        cy_prev = (self.prev_bbox[1] + self.prev_bbox[3]) / 2
        cx_curr = (self.bbox[0] + self.bbox[2]) / 2
        cy_curr = (self.bbox[1] + self.bbox[3]) / 2
        self.velocity = (cx_curr - cx_prev, cy_curr - cy_prev)

    def add_crop(self, crop: np.ndarray) -> None:
        self.appearance_crops.append(crop)
        if len(self.appearance_crops) > self.MAX_CROPS:
            self.appearance_crops.pop(0)

    def to_dict(self) -> dict:
        return {
            "track_id": self.track_id,
            "state": self.state.value,
            "visitor_id": self.visitor_id,
            "bbox": self.bbox,
            "center": self.center,
            "duration_sec": round(self.duration_sec, 2),
            "hit_count": self.hit_count,
            "current_zone": self.current_zone,
            "is_staff": self.is_staff,
        }


class TrackRegistry:
    """
    Maintains state for all tracks seen in the current session.
    Provides methods for lifecycle transitions and event detection.
    """

    def __init__(self, max_age: int = 30, min_hits: int = 3):
        self.max_age = max_age
        self.min_hits = min_hits
        self._tracks: Dict[int, TrackInfo] = {}
        self._dead_tracks: Dict[int, TrackInfo] = {}

    def get(self, track_id: int) -> Optional[TrackInfo]:
        return self._tracks.get(track_id)

    def get_all_active(self) -> List[TrackInfo]:
        return [
            t for t in self._tracks.values()
            if t.state in (TrackState.CONFIRMED, TrackState.LOST)
        ]

    def get_confirmed(self) -> List[TrackInfo]:
        return [t for t in self._tracks.values() if t.state == TrackState.CONFIRMED]

    def update(
        self,
        active_track_ids: List[int],
        track_bboxes: Dict[int, Tuple[float, float, float, float]],
        track_confs: Dict[int, float],
        frame_number: int,
        timestamp: float,
        frame: Optional[np.ndarray] = None,
    ) -> "TrackUpdateResult":
        """
        Update registry with latest ByteTrack output.

        Args:
            active_track_ids: track IDs reported by ByteTrack this frame
            track_bboxes:     {track_id: (x1,y1,x2,y2)}
            track_confs:      {track_id: confidence}
            frame_number:     current frame index
            timestamp:        UNIX epoch
            frame:            BGR frame for crop extraction (optional)

        Returns:
            TrackUpdateResult with lists of newly_confirmed and newly_dead tracks
        """
        active_set = set(active_track_ids)
        newly_confirmed: List[TrackInfo] = []
        newly_dead:      List[TrackInfo] = []

        # ── Update or create tracks that are currently visible ───────────────
        for tid in active_set:
            bbox = track_bboxes.get(tid, (0, 0, 0, 0))
            conf = track_confs.get(tid, 1.0)

            if tid not in self._tracks:
                # Brand new track
                track = TrackInfo(
                    track_id=tid,
                    state=TrackState.TENTATIVE,
                    bbox=bbox,
                    first_seen_ts=timestamp,
                    last_seen_ts=timestamp,
                    first_seen_frame=frame_number,
                    last_seen_frame=frame_number,
                    hit_count=1,
                )
                self._tracks[tid] = track
                logger.debug("New tentative track: %d", tid)
            else:
                track = self._tracks[tid]
                track.prev_bbox = track.bbox
                track.bbox = bbox
                track.last_seen_ts = timestamp
                track.last_seen_frame = frame_number
                track.hit_count += 1
                track.lost_count = 0
                track.update_velocity()

                if track.state == TrackState.LOST:
                    track.state = TrackState.CONFIRMED  # recovered from lost
                    logger.debug("Track %d recovered from LOST", tid)

            track = self._tracks[tid]

            # Extract appearance crop
            if frame is not None:
                x1, y1, x2, y2 = [int(v) for v in bbox]
                x1, y1 = max(0, x1), max(0, y1)
                x2 = min(frame.shape[1], x2)
                y2 = min(frame.shape[0], y2)
                if x2 > x1 and y2 > y1:
                    crop = frame[y1:y2, x1:x2]
                    track.add_crop(crop)

            # TENTATIVE → CONFIRMED transition
            if track.state == TrackState.TENTATIVE and track.hit_count >= self.min_hits:
                track.state = TrackState.CONFIRMED
                track.confirmed_ts = timestamp
                newly_confirmed.append(track)
                logger.debug("Track %d confirmed (hits=%d)", tid, track.hit_count)

        # ── Handle tracks NOT seen this frame ──────────────────────────────
        missing_ids = set(self._tracks.keys()) - active_set
        for tid in missing_ids:
            track = self._tracks[tid]
            if track.state == TrackState.DEAD:
                continue

            track.lost_count += 1

            if track.state == TrackState.CONFIRMED:
                track.state = TrackState.LOST
                logger.debug("Track %d → LOST (lost_count=%d)", tid, track.lost_count)

            if track.lost_count > self.max_age:
                track.state = TrackState.DEAD
                track.dead_ts = timestamp
                newly_dead.append(track)
                self._dead_tracks[tid] = track
                logger.debug("Track %d → DEAD after %d lost frames", tid, track.lost_count)

        # Clean up dead tracks from active dict
        for dead in newly_dead:
            self._tracks.pop(dead.track_id, None)

        return TrackUpdateResult(
            newly_confirmed=newly_confirmed,
            newly_dead=newly_dead,
            active_confirmed=self.get_confirmed(),
        )

    def set_visitor_id(self, track_id: int, visitor_id: str) -> None:
        if track_id in self._tracks:
            self._tracks[track_id].visitor_id = visitor_id

    def set_staff(self, track_id: int, is_staff: bool) -> None:
        if track_id in self._tracks:
            self._tracks[track_id].is_staff = is_staff

    def set_zone(self, track_id: int, zone: Optional[str]) -> None:
        if track_id in self._tracks:
            self._tracks[track_id].current_zone = zone

    def summary(self) -> dict:
        confirmed = self.get_confirmed()
        return {
            "total_active": len(self._tracks),
            "confirmed": len(confirmed),
            "staff": sum(1 for t in confirmed if t.is_staff),
            "customers": sum(1 for t in confirmed if not t.is_staff),
        }


@dataclass
class TrackUpdateResult:
    """Result of one registry update cycle."""
    newly_confirmed: List[TrackInfo]    # tracks that just became CONFIRMED (emit ENTRY)
    newly_dead:      List[TrackInfo]    # tracks that died this frame (emit EXIT)
    active_confirmed: List[TrackInfo]   # all currently CONFIRMED tracks


class ByteTrackWrapper:
    """
    High-level ByteTrack wrapper for use with PersonDetector.detect_tracked().

    When using ultralytics model.track(), the tracker is managed internally by
    ultralytics and track_ids are assigned automatically. This wrapper takes
    the TrackedFrameResult and feeds it into the TrackRegistry.

    Usage:
        detector = PersonDetector("yolo11n.pt")
        btracker = ByteTrackWrapper(max_age=30, min_hits=3)

        result = detector.detect_tracked(frame, frame_number=n)
        update = btracker.update_from_tracked_result(result, timestamp=t, frame=frame)

        for track in update.newly_confirmed:
            # emit ENTRY event
        for track in update.newly_dead:
            # emit EXIT event
    """

    def __init__(self, max_age: int = 30, min_hits: int = 3):
        self.registry = TrackRegistry(max_age=max_age, min_hits=min_hits)

    def update_from_tracked_result(
        self,
        result: "TrackedFrameResult",  # from detect.py
        timestamp: float,
        frame: Optional[np.ndarray] = None,
    ) -> TrackUpdateResult:
        from pipeline.detect import TrackedFrameResult  # avoid circular

        active_ids = [t.track_id for t in result.tracks]
        bboxes     = {t.track_id: t.bbox         for t in result.tracks}
        confs      = {t.track_id: t.confidence   for t in result.tracks}

        return self.registry.update(
            active_track_ids=active_ids,
            track_bboxes=bboxes,
            track_confs=confs,
            frame_number=result.frame_number,
            timestamp=timestamp,
            frame=frame,
        )

    def get_track(self, track_id: int) -> Optional[TrackInfo]:
        return self.registry.get(track_id)

    def get_confirmed_tracks(self) -> List[TrackInfo]:
        return self.registry.get_confirmed()

    def summary(self) -> dict:
        return self.registry.summary()

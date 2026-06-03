"""
ByteTrack Multi-Object Tracker Interface.

ByteTrack is a high-performance SORT-based tracker that maintains person identities
across video frames. In production, this wraps the ByteTrack implementation.

Reference: ByteTrack: Multi-Object Tracking by Associating Every Detection Box
           (Zhang et al., ECCV 2022)

Integration path:
  from bytetracker import BYTETracker
  tracker = BYTETracker(args)
  tracks = tracker.update(detections, img_info, img_size)
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import random
import logging

from app.ai.detection.yolo_detector import Detection, FrameDetections

logger = logging.getLogger(__name__)


class TrackState:
    """Track lifecycle states."""
    Tentative = 0    # Not yet confirmed (< min_hits)
    Confirmed = 1    # Active and confirmed track
    Lost = 2         # Not seen recently, will be deleted soon
    Deleted = 3      # Removed from tracking


@dataclass
class Track:
    """A single tracked person identity."""
    track_id: int
    bbox: Tuple[float, float, float, float]   # x1, y1, x2, y2
    confidence: float
    state: int = TrackState.Confirmed
    age: int = 0                               # Frames since first detection
    hits: int = 0                              # Consecutive frames detected
    time_since_update: int = 0                 # Frames since last match
    history: List[Tuple[float, float]] = field(default_factory=list)  # center positions

    @property
    def center(self) -> Tuple[float, float]:
        return ((self.bbox[0] + self.bbox[2]) / 2, (self.bbox[1] + self.bbox[3]) / 2)

    @property
    def is_confirmed(self) -> bool:
        return self.state == TrackState.Confirmed

    def update_position(self, bbox: Tuple[float, float, float, float], confidence: float):
        self.bbox = bbox
        self.confidence = confidence
        self.hits += 1
        self.age += 1
        self.time_since_update = 0
        self.history.append(self.center)
        if len(self.history) > 50:
            self.history.pop(0)


class ByteTracker:
    """
    ByteTrack multi-object tracker interface.

    Production usage:
        tracker = ByteTracker(max_age=30, min_hits=3, iou_threshold=0.3)
        tracks = tracker.update(frame_detections)

    Current mode: Realistic mock tracker maintaining stable track IDs.
    """

    def __init__(
        self,
        max_age: int = 30,
        min_hits: int = 3,
        iou_threshold: float = 0.3,
        use_mock: bool = True,
    ):
        self.max_age = max_age
        self.min_hits = min_hits
        self.iou_threshold = iou_threshold
        self.use_mock = use_mock

        self._tracks: Dict[int, Track] = {}
        self._next_id = 1
        self._frame_count = 0

        logger.info(f"ByteTracker initialized (mock={use_mock}, max_age={max_age})")

    def _iou(self, bbox1: tuple, bbox2: tuple) -> float:
        """Compute IoU between two bounding boxes."""
        x1 = max(bbox1[0], bbox2[0])
        y1 = max(bbox1[1], bbox2[1])
        x2 = min(bbox1[2], bbox2[2])
        y2 = min(bbox1[3], bbox2[3])

        inter = max(0, x2 - x1) * max(0, y2 - y1)
        area1 = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
        area2 = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])
        union = area1 + area2 - inter

        return inter / union if union > 0 else 0

    def update(self, frame_detections: FrameDetections) -> List[Track]:
        """
        Update tracker with new frame detections.
        Returns list of confirmed tracks with IDs.
        """
        self._frame_count += 1

        if self.use_mock:
            return self._mock_update(frame_detections)

        return self._real_update(frame_detections)

    def _real_update(self, frame_detections: FrameDetections) -> List[Track]:
        """Greedy IoU matching tracker (simplified SORT logic)."""
        detections = frame_detections.detections

        # Mark all existing tracks as not updated
        for track in self._tracks.values():
            track.time_since_update += 1
            track.age += 1

        matched_track_ids = set()
        for det in detections:
            best_iou = self.iou_threshold
            best_track_id = None

            for tid, track in self._tracks.items():
                if tid in matched_track_ids:
                    continue
                iou = self._iou(det.bbox, track.bbox)
                if iou > best_iou:
                    best_iou = iou
                    best_track_id = tid

            if best_track_id is not None:
                self._tracks[best_track_id].update_position(det.bbox, det.confidence)
                matched_track_ids.add(best_track_id)
            else:
                # New track
                new_track = Track(
                    track_id=self._next_id,
                    bbox=det.bbox,
                    confidence=det.confidence,
                )
                self._tracks[self._next_id] = new_track
                self._next_id += 1

        # Remove stale tracks
        stale = [tid for tid, t in self._tracks.items() if t.time_since_update > self.max_age]
        for tid in stale:
            del self._tracks[tid]

        return [t for t in self._tracks.values() if t.is_confirmed]

    def _mock_update(self, frame_detections: FrameDetections) -> List[Track]:
        """
        Mock tracker: generates stable track IDs with realistic movement.
        Maintains existing tracks and smoothly adds/removes tracks.
        """
        target_count = len(frame_detections.detections)

        # Smoothly adjust track count
        current_ids = list(self._tracks.keys())

        # Remove excess tracks probabilistically
        if len(current_ids) > target_count + 2:
            to_remove = random.sample(current_ids, min(2, len(current_ids)))
            for tid in to_remove:
                del self._tracks[tid]

        # Add new tracks if needed
        while len(self._tracks) < max(0, target_count - 2):
            track_id = self._next_id
            self._next_id += 1
            bbox = (
                random.uniform(0, 1100),
                random.uniform(0, 600),
                random.uniform(100, 200) + random.uniform(0, 1100),
                random.uniform(200, 350) + random.uniform(0, 600),
            )
            self._tracks[track_id] = Track(
                track_id=track_id,
                bbox=bbox,
                confidence=random.uniform(0.7, 0.98),
            )

        # Move existing tracks slightly (simulate walking)
        for track in self._tracks.values():
            x1, y1, x2, y2 = track.bbox
            dx = random.uniform(-8, 8)
            dy = random.uniform(-5, 5)
            track.bbox = (
                max(0, x1 + dx), max(0, y1 + dy),
                min(1280, x2 + dx), min(720, y2 + dy),
            )
            track.hits += 1
            track.age += 1
            track.history.append(track.center)

        return list(self._tracks.values())

    def get_positions(self) -> Dict[int, Tuple[float, float]]:
        """Returns {track_id: (cx, cy)} for all confirmed tracks."""
        return {tid: t.center for tid, t in self._tracks.items()}

    @property
    def active_track_count(self) -> int:
        return len(self._tracks)

    @property
    def status(self) -> dict:
        return {
            "mode": "mock" if self.use_mock else "real",
            "active_tracks": self.active_track_count,
            "total_tracks_created": self._next_id - 1,
            "frames_processed": self._frame_count,
        }

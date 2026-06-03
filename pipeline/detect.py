"""
pipeline/detect.py
==================
YOLOv11 Person Detector

Wraps ultralytics YOLO to:
  - Detect only class 0 (person)
  - Return ALL detections above a low confidence floor (no suppression)
  - Provide a clean Detection dataclass for downstream components
  - Support both real video frames and mock detections for testing

Production swap path:
  detector = PersonDetector(model_path="yolo11n.pt")   # nano
  detector = PersonDetector(model_path="yolo11s.pt")   # small (better accuracy)
  detector = PersonDetector(model_path="yolo11m.pt")   # medium
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import List, Optional

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    """
    A single person detection from one video frame.
    All coordinates are in pixel space of the source frame.
    """
    bbox: tuple[float, float, float, float]   # (x1, y1, x2, y2)
    confidence: float
    class_id: int = 0                          # 0 = person (COCO)

    @property
    def center(self) -> tuple[float, float]:
        return (
            (self.bbox[0] + self.bbox[2]) / 2,
            (self.bbox[1] + self.bbox[3]) / 2,
        )

    @property
    def width(self) -> float:
        return self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> float:
        return self.bbox[3] - self.bbox[1]

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def xyxy(self) -> np.ndarray:
        return np.array(self.bbox, dtype=np.float32)


@dataclass
class FrameResult:
    """All detections from one processed frame."""
    frame_number: int
    timestamp: float           # UNIX epoch seconds
    detections: List[Detection]
    inference_ms: float = 0.0
    frame_width: int = 1280
    frame_height: int = 720

    @property
    def person_count(self) -> int:
        return len(self.detections)


class PersonDetector:
    """
    YOLOv11 person-only detector.

    Usage:
        detector = PersonDetector(model_path="yolo11n.pt", conf_threshold=0.25)
        result   = detector.detect(frame, frame_number=42)

    Design notes:
    - conf_threshold is intentionally LOW (0.25) to avoid suppressing
      partially occluded or distant persons. Downstream tracker handles FP filtering.
    - Only class 0 (person) is forwarded; all other classes are discarded.
    - Inference time is tracked for pipeline profiling.
    """

    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        conf_threshold: float = 0.25,
        iou_threshold: float = 0.45,
        device: str = "cpu",
    ):
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.device = device
        self._model = None
        self._load_model()

    def _load_model(self) -> None:
        try:
            from ultralytics import YOLO
            self._model = YOLO(self.model_path)
            self._model.to(self.device)
            logger.info(
                "YOLOv11 loaded: model=%s device=%s conf=%.2f",
                self.model_path, self.device, self.conf_threshold,
            )
        except ImportError:
            logger.error(
                "ultralytics not installed. Run: pip install ultralytics"
            )
            raise
        except Exception as exc:
            logger.error("Failed to load YOLO model %s: %s", self.model_path, exc)
            raise

    def detect(
        self,
        frame: np.ndarray,
        frame_number: int = 0,
        timestamp: Optional[float] = None,
    ) -> FrameResult:
        """
        Run YOLOv11 inference on a single BGR frame.

        Args:
            frame:        BGR numpy array (H×W×3)
            frame_number: sequential frame index
            timestamp:    UNIX epoch; defaults to current time

        Returns:
            FrameResult with all person detections
        """
        if timestamp is None:
            timestamp = time.time()

        t0 = time.perf_counter()
        results = self._model(
            frame,
            classes=[0],                    # persons only
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            verbose=False,
        )
        inference_ms = (time.perf_counter() - t0) * 1000

        detections: List[Detection] = []
        for result in results:
            if result.boxes is None:
                continue
            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                conf = float(box.conf[0])
                cls  = int(box.cls[0])
                # Double-check class (should always be 0 since we filtered)
                if cls == 0:
                    detections.append(Detection(
                        bbox=(x1, y1, x2, y2),
                        confidence=round(conf, 4),
                    ))

        h, w = frame.shape[:2]
        return FrameResult(
            frame_number=frame_number,
            timestamp=timestamp,
            detections=detections,
            inference_ms=round(inference_ms, 2),
            frame_width=w,
            frame_height=h,
        )

    def detect_tracked(
        self,
        frame: np.ndarray,
        frame_number: int = 0,
        timestamp: Optional[float] = None,
        tracker: str = "bytetrack.yaml",
        persist: bool = True,
    ) -> "TrackedFrameResult":
        """
        Run YOLOv11 + ByteTrack in a single ultralytics call.
        Use this when you want to leverage ultralytics built-in tracker.

        Returns TrackedFrameResult with track_ids assigned.
        """
        if timestamp is None:
            timestamp = time.time()

        t0 = time.perf_counter()
        results = self._model.track(
            frame,
            classes=[0],
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            persist=persist,
            tracker=tracker,
            verbose=False,
        )
        inference_ms = (time.perf_counter() - t0) * 1000

        tracked: List["TrackedDetection"] = []
        for result in results:
            if result.boxes is None or result.boxes.id is None:
                continue
            for box, track_id in zip(result.boxes, result.boxes.id):
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                conf = float(box.conf[0])
                tid  = int(track_id)
                tracked.append(TrackedDetection(
                    bbox=(x1, y1, x2, y2),
                    confidence=round(conf, 4),
                    track_id=tid,
                ))

        h, w = frame.shape[:2]
        return TrackedFrameResult(
            frame_number=frame_number,
            timestamp=timestamp,
            tracks=tracked,
            inference_ms=round(inference_ms, 2),
            frame_width=w,
            frame_height=h,
        )

    @property
    def model_info(self) -> dict:
        return {
            "model_path": self.model_path,
            "device": self.device,
            "conf_threshold": self.conf_threshold,
            "iou_threshold": self.iou_threshold,
        }


@dataclass
class TrackedDetection:
    """A detection that already has a ByteTrack ID assigned."""
    bbox: tuple[float, float, float, float]
    confidence: float
    track_id: int
    class_id: int = 0

    @property
    def center(self) -> tuple[float, float]:
        return (
            (self.bbox[0] + self.bbox[2]) / 2,
            (self.bbox[1] + self.bbox[3]) / 2,
        )

    @property
    def area(self) -> float:
        w = self.bbox[2] - self.bbox[0]
        h = self.bbox[3] - self.bbox[1]
        return w * h


@dataclass
class TrackedFrameResult:
    """Frame result when using detect_tracked (YOLO+ByteTrack combined)."""
    frame_number: int
    timestamp: float
    tracks: List[TrackedDetection]
    inference_ms: float = 0.0
    frame_width: int = 1280
    frame_height: int = 720

    def get_active_track_ids(self) -> List[int]:
        return [t.track_id for t in self.tracks]

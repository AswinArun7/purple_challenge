"""
YOLOv11 Person Detector Interface.

In production, this would load a real YOLOv11 model and process frames.
Here we provide a production-ready interface with mock detection output
that matches the exact format a real YOLOv11 would return.

Integration path:
  from ultralytics import YOLO
  model = YOLO(settings.YOLO_MODEL_PATH)
  results = model(frame, classes=[0])  # class 0 = person
"""

from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from datetime import datetime
import random
import logging

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    """A single person detection from YOLOv11."""
    bbox: Tuple[float, float, float, float]   # x1, y1, x2, y2
    confidence: float
    class_id: int = 0                          # 0 = person (COCO)
    class_name: str = "person"
    track_id: Optional[int] = None            # Assigned by ByteTrack


@dataclass
class FrameDetections:
    """All detections from a single frame."""
    frame_number: int
    timestamp: datetime
    detections: List[Detection] = field(default_factory=list)
    inference_time_ms: float = 0.0
    frame_width: int = 1280
    frame_height: int = 720


class YOLOv11Detector:
    """
    YOLOv11 person detector interface.

    Production usage:
        detector = YOLOv11Detector(model_path="yolov11n.pt", confidence=0.5)
        frame_detections = detector.detect(frame, frame_number)

    Current mode: Mock detections simulating a real retail store scenario.
    """

    def __init__(
        self,
        model_path: str = "models/yolov11n.pt",
        confidence_threshold: float = 0.5,
        device: str = "cpu",
        use_mock: bool = True,
    ):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.device = device
        self.use_mock = use_mock
        self._model = None
        self._is_loaded = False

        if not use_mock:
            self._load_model()
        else:
            logger.info("YOLOv11Detector initialized in MOCK mode")

    def _load_model(self):
        """Load real YOLOv11 model via ultralytics."""
        try:
            from ultralytics import YOLO
            self._model = YOLO(self.model_path)
            self._model.to(self.device)
            self._is_loaded = True
            logger.info(f"YOLOv11 model loaded: {self.model_path} on {self.device}")
        except ImportError:
            logger.warning("ultralytics not installed. Switching to mock mode.")
            self.use_mock = True
        except Exception as e:
            logger.error(f"Failed to load YOLOv11 model: {e}. Switching to mock mode.")
            self.use_mock = True

    def detect(self, frame=None, frame_number: int = 0) -> FrameDetections:
        """
        Run person detection on a frame.
        Returns FrameDetections with all detected persons.
        """
        if not self.use_mock and self._is_loaded and frame is not None:
            return self._real_detect(frame, frame_number)
        return self._mock_detect(frame_number)

    def _real_detect(self, frame, frame_number: int) -> FrameDetections:
        """Real YOLOv11 inference path."""
        import time
        start = time.time()
        results = self._model(frame, classes=[0], conf=self.confidence_threshold, verbose=False)
        inference_ms = (time.time() - start) * 1000

        detections = []
        for r in results:
            for box in r.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                conf = float(box.conf[0])
                detections.append(Detection(
                    bbox=(x1, y1, x2, y2),
                    confidence=conf,
                ))

        return FrameDetections(
            frame_number=frame_number,
            timestamp=datetime.utcnow(),
            detections=detections,
            inference_time_ms=round(inference_ms, 2),
        )

    def _mock_detect(self, frame_number: int) -> FrameDetections:
        """
        Generates realistic mock detections for demo/testing.
        Simulates 5-25 people in a retail store environment.
        """
        # Time-based variation: more people during midday and evening
        hour = datetime.now().hour
        base_count = 8
        if 11 <= hour <= 14:   base_count = 18
        elif 17 <= hour <= 20: base_count = 22
        elif 9 <= hour <= 11:  base_count = 12

        num_people = max(0, int(random.gauss(base_count, 3)))
        num_people = min(num_people, 30)

        detections = []
        for i in range(num_people):
            x1 = random.uniform(0, 1100)
            y1 = random.uniform(0, 620)
            w = random.uniform(60, 120)
            h = random.uniform(150, 280)
            conf = random.uniform(self.confidence_threshold, 0.99)
            detections.append(Detection(
                bbox=(x1, y1, x1 + w, y1 + h),
                confidence=round(conf, 3),
            ))

        return FrameDetections(
            frame_number=frame_number,
            timestamp=datetime.utcnow(),
            detections=detections,
            inference_time_ms=round(random.uniform(8, 18), 2),
        )

    @property
    def status(self) -> dict:
        return {
            "mode": "mock" if self.use_mock else "real",
            "model_path": self.model_path,
            "device": self.device,
            "confidence_threshold": self.confidence_threshold,
            "is_loaded": self._is_loaded,
        }

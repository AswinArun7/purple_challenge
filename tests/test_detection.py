"""
tests/test_detection.py
=======================
Tests for pipeline/detect.py — PersonDetector

Tests run without requiring a real YOLO model or video file.
All ultralytics calls are mocked via unittest.mock.
"""

from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def blank_frame():
    """1280×720 blank BGR frame."""
    return np.zeros((720, 1280, 3), dtype=np.uint8)


@pytest.fixture
def mock_yolo_result():
    """Mimics the ultralytics Results object."""
    box = MagicMock()
    box.xyxy = [np.array([100.0, 200.0, 200.0, 400.0])]
    box.conf  = [np.array(0.91)]
    box.cls   = [np.array(0)]   # person

    result = MagicMock()
    result.boxes = [box]
    return [result]


@pytest.fixture
def mock_yolo_no_detections():
    result = MagicMock()
    result.boxes = []
    return [result]


# ─── Tests ────────────────────────────────────────────────────────────────────

class TestDetection:

    @patch("ultralytics.YOLO")
    def test_detector_loads_model(self, MockYOLO):
        from pipeline.detect import PersonDetector
        detector = PersonDetector(model_path="yolo11n.pt", device="cpu")
        MockYOLO.assert_called_once_with("yolo11n.pt")

    @patch("ultralytics.YOLO")
    def test_detect_returns_frame_result(self, MockYOLO, blank_frame, mock_yolo_result):
        from pipeline.detect import PersonDetector, FrameResult

        MockYOLO.return_value.return_value = mock_yolo_result
        detector = PersonDetector(model_path="yolo11n.pt")
        result = detector.detect(blank_frame, frame_number=1)

        assert isinstance(result, FrameResult)
        assert result.frame_number == 1
        assert result.frame_width == 1280
        assert result.frame_height == 720

    @patch("ultralytics.YOLO")
    def test_detect_extracts_person_bbox(self, MockYOLO, blank_frame, mock_yolo_result):
        from pipeline.detect import PersonDetector

        MockYOLO.return_value.return_value = mock_yolo_result
        detector = PersonDetector(model_path="yolo11n.pt")
        result = detector.detect(blank_frame)

        assert len(result.detections) == 1
        det = result.detections[0]
        assert det.bbox == (100.0, 200.0, 200.0, 400.0)
        assert det.confidence == pytest.approx(0.91, abs=0.001)
        assert det.class_id == 0

    @patch("ultralytics.YOLO")
    def test_detect_no_detections(self, MockYOLO, blank_frame, mock_yolo_no_detections):
        from pipeline.detect import PersonDetector

        MockYOLO.return_value.return_value = mock_yolo_no_detections
        detector = PersonDetector()
        result = detector.detect(blank_frame)

        assert result.person_count == 0
        assert result.detections == []

    @patch("ultralytics.YOLO")
    def test_detect_multiple_persons(self, MockYOLO, blank_frame):
        from pipeline.detect import PersonDetector

        def make_box(x1, y1, x2, y2, conf):
            b = MagicMock()
            b.xyxy = [np.array([x1, y1, x2, y2])]
            b.conf  = [np.array(conf)]
            b.cls   = [np.array(0)]
            return b

        result_mock = MagicMock()
        result_mock.boxes = [
            make_box(10, 20, 80, 200, 0.85),
            make_box(300, 50, 380, 250, 0.72),
            make_box(600, 100, 660, 300, 0.91),
        ]
        MockYOLO.return_value.return_value = [result_mock]

        detector = PersonDetector()
        result = detector.detect(blank_frame)
        assert result.person_count == 3

    @patch("ultralytics.YOLO")
    def test_low_confidence_not_filtered(self, MockYOLO, blank_frame):
        """Requirement: do not suppress low-confidence detections."""
        from pipeline.detect import PersonDetector

        low_conf_box = MagicMock()
        low_conf_box.xyxy = [np.array([50.0, 50.0, 100.0, 150.0])]
        low_conf_box.conf  = [np.array(0.27)]   # low confidence
        low_conf_box.cls   = [np.array(0)]

        result_mock = MagicMock()
        result_mock.boxes = [low_conf_box]
        MockYOLO.return_value.return_value = [result_mock]

        detector = PersonDetector(conf_threshold=0.25)
        result = detector.detect(blank_frame)

        # Must NOT filter out even low-confidence detections
        assert result.person_count == 1
        assert result.detections[0].confidence == pytest.approx(0.27, abs=0.001)

    def test_detection_center(self):
        from pipeline.detect import Detection
        det = Detection(bbox=(100.0, 200.0, 300.0, 400.0), confidence=0.9)
        cx, cy = det.center
        assert cx == pytest.approx(200.0)
        assert cy == pytest.approx(300.0)

    def test_detection_area(self):
        from pipeline.detect import Detection
        det = Detection(bbox=(0.0, 0.0, 60.0, 120.0), confidence=0.8)
        assert det.area == pytest.approx(7200.0)

    @patch("ultralytics.YOLO")
    def test_inference_time_recorded(self, MockYOLO, blank_frame, mock_yolo_result):
        from pipeline.detect import PersonDetector

        MockYOLO.return_value.return_value = mock_yolo_result
        detector = PersonDetector()
        result = detector.detect(blank_frame)
        assert result.inference_ms >= 0.0

    @patch("ultralytics.YOLO")
    def test_timestamp_assigned(self, MockYOLO, blank_frame, mock_yolo_result):
        from pipeline.detect import PersonDetector

        MockYOLO.return_value.return_value = mock_yolo_result
        detector = PersonDetector()
        before = time.time()
        result = detector.detect(blank_frame)
        after = time.time()
        assert before <= result.timestamp <= after

    @patch("ultralytics.YOLO")
    def test_model_info(self, MockYOLO):
        from pipeline.detect import PersonDetector
        detector = PersonDetector(model_path="yolo11s.pt", device="cuda")
        info = detector.model_info
        assert info["model_path"] == "yolo11s.pt"
        assert info["device"] == "cuda"

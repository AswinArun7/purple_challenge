"""
pipeline/run.py
===============
Pipeline Orchestrator — Main Entry Point

Wires all components together into a frame-by-frame processing loop:

  for each frame:
    1. detect.py  → PersonDetector.detect_tracked()
    2. tracker.py → ByteTrackWrapper.update_from_tracked_result()
       - newly_confirmed tracks → assign visitor_id via reid.py → emit ENTRY
       - newly_dead tracks      → archive visitor via reid.py → emit EXIT
    3. reid.py    → ReIDModule.assign_visitor() / on_track_exit()
    4. zones.py   → ZoneEngine.update() per confirmed track → emit zone events
    5. emit.py    → EventEmitter.emit_many()

Supports:
  - Real video file (.mp4, .avi, .mkv)
  - RTSP stream URL
  - Webcam index (integer)
  - Mock mode (no video) for testing/demo
  - CLI via argparse

Usage:
    python -m pipeline.run --camera CAM_ENTRY_01 --source /path/to/video.mp4
    python -m pipeline.run --camera CAM_FLOOR_01 --source rtsp://192.168.1.100/stream
    python -m pipeline.run --mock  # runs with simulated detections
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from datetime import datetime, timezone
from typing import Optional

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None
import numpy as np

from pipeline.config import (
    CAMERAS,
    STORE_ID,
    YOLO_MODEL_PATH,
    YOLO_DEVICE,
    YOLO_CONF_THRESHOLD,
    YOLO_IOU_THRESHOLD,
    TRACK_MAX_AGE,
    TRACK_MIN_HITS,
)
from pipeline.detect import PersonDetector, TrackedFrameResult, TrackedDetection
from pipeline.tracker import ByteTrackWrapper, TrackState
from pipeline.reid import ReIDModule
from pipeline.zones import ZoneEngine
from pipeline.emit import (
    EventEmitter,
    make_entry_event,
    make_exit_event,
    make_zone_enter_event,
    make_zone_exit_event,
    make_zone_dwell_event,
    make_billing_join_event,
    make_billing_abandon_event,
    make_reentry_event,
    StoreEvent,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("pipeline.run")


# ─── Mock Frame Generator ─────────────────────────────────────────────────────

class MockFrameGenerator:
    """
    Generates synthetic TrackedFrameResult objects for testing/demo
    without a real video source or YOLO model.

    Simulates:
      - 3-12 people moving through zones
      - Random track entries and exits
      - Gradual position drift
    """

    def __init__(self, width: int = 1280, height: int = 720, fps: float = 25.0):
        self.width = width
        self.height = height
        self.fps = fps
        self._tracks: dict[int, dict] = {}
        self._next_id = 1
        self._frame = 0
        self._rng = np.random.default_rng(42)

    def next_frame(self) -> tuple[np.ndarray, TrackedFrameResult]:
        self._frame += 1
        t = time.time()

        # Randomly add new tracks
        if len(self._tracks) < 10 and self._rng.random() < 0.08:
            tid = self._next_id
            self._next_id += 1
            self._tracks[tid] = {
                "x": float(self._rng.integers(100, self.width - 100)),
                "y": float(self._rng.integers(100, self.height - 100)),
                "vx": float(self._rng.uniform(-3, 3)),
                "vy": float(self._rng.uniform(-2, 2)),
                "conf": float(self._rng.uniform(0.6, 0.99)),
                "age": 0,
            }

        # Move existing tracks
        dead = []
        for tid, tr in self._tracks.items():
            tr["x"] = max(50, min(self.width - 50, tr["x"] + tr["vx"]))
            tr["y"] = max(50, min(self.height - 50, tr["y"] + tr["vy"]))
            # Small random walk
            tr["vx"] += self._rng.uniform(-0.5, 0.5)
            tr["vy"] += self._rng.uniform(-0.3, 0.3)
            tr["vx"] = max(-6, min(6, tr["vx"]))
            tr["vy"] = max(-4, min(4, tr["vy"]))
            tr["age"] += 1
            # Random exit after some frames
            if tr["age"] > self._rng.integers(80, 300):
                dead.append(tid)

        for tid in dead:
            del self._tracks[tid]

        # Build frame
        frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        frame[:] = (20, 18, 25)  # dark background

        detections = []
        for tid, tr in self._tracks.items():
            x, y = int(tr["x"]), int(tr["y"])
            x1, y1 = max(0, x - 30), max(0, y - 60)
            x2, y2 = min(self.width, x + 30), min(self.height, y + 60)
            if cv2:
                cv2.rectangle(frame, (x1, y1), (x2, y2), (100, 180, 255), 1)
            detections.append(TrackedDetection(
                bbox=(float(x1), float(y1), float(x2), float(y2)),
                confidence=tr["conf"],
                track_id=tid,
            ))

        result = TrackedFrameResult(
            frame_number=self._frame,
            timestamp=t,
            tracks=detections,
            inference_ms=1.2,
            frame_width=self.width,
            frame_height=self.height,
        )
        return frame, result


# ─── Main Pipeline Class ──────────────────────────────────────────────────────

class StorePipeline:
    """
    Full detection pipeline for one camera feed.

    Manages:
      - Video capture loop
      - Component orchestration (detect → track → reid → zones → emit)
      - Graceful shutdown on SIGINT/SIGTERM
      - Per-frame stats logging
    """

    def __init__(
        self,
        camera_id: str,
        source,
        model_path: str = YOLO_MODEL_PATH,
        device: str = YOLO_DEVICE,
        use_mock: bool = False,
        api_base_url: Optional[str] = None,
    ):
        self.camera_id = camera_id
        self.source = source
        self.use_mock = use_mock
        self._running = False
        self._frame_count = 0
        self._event_count = 0

        logger.info(
            "Initializing pipeline: camera=%s store=%s mock=%s",
            camera_id, STORE_ID, use_mock,
        )

        # ── Components ────────────────────────────────────────────────────────
        if not use_mock:
            self.detector = PersonDetector(
                model_path=model_path,
                conf_threshold=YOLO_CONF_THRESHOLD,
                iou_threshold=YOLO_IOU_THRESHOLD,
                device=device,
            )
        else:
            self.detector = None
            self._mock_gen = MockFrameGenerator()

        self.tracker = ByteTrackWrapper(
            max_age=TRACK_MAX_AGE,
            min_hits=TRACK_MIN_HITS,
        )
        self.reid = ReIDModule()
        self.zones = ZoneEngine()
        self.emitter = EventEmitter(
            api_base_url=api_base_url or "http://localhost:8000"
        )

        # Register shutdown handlers
        signal.signal(signal.SIGINT,  self._shutdown)
        signal.signal(signal.SIGTERM, self._shutdown)

    def run(self) -> None:
        """Main video capture and processing loop."""
        self._running = True

        if self.use_mock:
            logger.info("Running in MOCK mode (no video source required)")
            self._run_mock()
        else:
            self._run_video()

    def _run_video(self) -> None:
        if not cv2:
            logger.error("OpenCV (cv2) is required for real video mode but is not installed.")
            return
        cap = cv2.VideoCapture(self.source)
        if not cap.isOpened():
            logger.error("Cannot open video source: %s", self.source)
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        frame_delay = 1.0 / fps
        logger.info("Video opened: fps=%.1f source=%s", fps, self.source)

        try:
            while self._running:
                t_start = time.perf_counter()
                ret, frame = cap.read()
                if not ret:
                    logger.info("End of video stream")
                    break

                self._frame_count += 1
                timestamp = time.time()

                # Detect + Track (single YOLO call with ByteTrack)
                result = self.detector.detect_tracked(
                    frame,
                    frame_number=self._frame_count,
                    timestamp=timestamp,
                )

                self._process_result(frame, result, timestamp)

                # Throttle to real-time
                elapsed = time.perf_counter() - t_start
                if elapsed < frame_delay:
                    time.sleep(frame_delay - elapsed)

        finally:
            cap.release()
            self.emitter.flush()
            logger.info(
                "Pipeline stopped: frames=%d events=%d",
                self._frame_count, self._event_count,
            )

    def _run_mock(self, max_frames: int = 5000) -> None:
        frame_delay = 1.0 / 25.0
        logger.info("Mock pipeline running for %d frames", max_frames)

        try:
            for _ in range(max_frames):
                if not self._running:
                    break

                frame, result = self._mock_gen.next_frame()
                self._frame_count += 1
                self._process_result(frame, result, result.timestamp)
                time.sleep(frame_delay)

        finally:
            self.emitter.flush()
            logger.info(
                "Mock pipeline done: frames=%d events=%d",
                self._frame_count, self._event_count,
            )

    def _process_result(
        self,
        frame: np.ndarray,
        result: TrackedFrameResult,
        timestamp: float,
    ) -> None:
        """
        Core per-frame processing:
          tracker → reid → zones → emit
        """
        events: list[StoreEvent] = []

        # ── Tracker Update ────────────────────────────────────────────────────
        update = self.tracker.update_from_tracked_result(result, timestamp, frame)

        # ── Newly Confirmed Tracks → ENTRY ────────────────────────────────────
        for track in update.newly_confirmed:
            visitor_id, is_reentry = self.reid.assign_visitor(
                track_id=track.track_id,
                crops=track.appearance_crops,
                bbox_area=track.area,
                timestamp=timestamp,
                entry_zone="ENTRANCE",
            )

            # Set visitor_id in registry
            self.tracker.registry.set_visitor_id(track.track_id, visitor_id)

            # Check staff status from gallery
            if self.reid.is_staff(track.track_id):
                self.tracker.registry.set_staff(track.track_id, True)

            is_staff = self.reid.is_staff(track.track_id)

            # Emit REENTRY if applicable
            if is_reentry:
                events.append(make_reentry_event(
                    visitor_id=visitor_id,
                    camera_id=self.camera_id,
                    confidence=track.confidence,
                    timestamp=timestamp,
                    metadata={"track_id": track.track_id},
                ))

            # Emit ENTRY
            events.append(make_entry_event(
                visitor_id=visitor_id,
                camera_id=self.camera_id,
                confidence=track.confidence,
                timestamp=timestamp,
                is_staff=is_staff,
            ))

            logger.debug(
                "ENTRY: visitor=%s track=%d reentry=%s staff=%s",
                visitor_id, track.track_id, is_reentry, is_staff,
            )

        # ── Newly Dead Tracks → EXIT ──────────────────────────────────────────
        for track in update.newly_dead:
            visitor_id = self.reid.get_visitor_id(track.track_id)
            if visitor_id is None:
                continue

            # Final zone cleanup
            zone_events = self.zones.on_track_dead(
                track.track_id, timestamp, visitor_id
            )
            for ze in zone_events:
                events.extend(self._zone_event_to_store_events(ze, track, visitor_id))

            # Archive to gallery
            session = self.reid.on_track_exit(
                track_id=track.track_id,
                crops=track.appearance_crops,
                bbox_area=track.area,
                timestamp=timestamp,
            )

            dwell_ms = int(session.duration_sec * 1000) if session else None
            is_staff = session.is_staff if session else False

            events.append(make_exit_event(
                visitor_id=visitor_id,
                camera_id=self.camera_id,
                confidence=track.confidence,
                timestamp=timestamp,
                is_staff=is_staff,
                dwell_ms=dwell_ms,
            ))
            logger.debug(
                "EXIT: visitor=%s track=%d dwell_sec=%.1f staff=%s",
                visitor_id, track.track_id,
                (dwell_ms or 0) / 1000, is_staff,
            )

        # ── Zone Updates for all confirmed tracks ─────────────────────────────
        for track in update.active_confirmed:
            visitor_id = self.reid.get_visitor_id(track.track_id)
            if visitor_id is None:
                continue

            is_staff = track.is_staff
            zone_events = self.zones.update(
                track_id=track.track_id,
                center=track.center,
                timestamp=timestamp,
                visitor_id=visitor_id,
            )

            for ze in zone_events:
                self.reid.on_zone_enter(track.track_id, ze.zone_id or "")
                new_events = self._zone_event_to_store_events(ze, track, visitor_id)
                events.extend(new_events)

        # ── Emit all events ───────────────────────────────────────────────────
        self.emitter.emit_many(events)
        self._event_count += len(events)

        # Periodic stats log
        if self._frame_count % 250 == 0:
            ts = self.tracker.summary()
            re = self.reid.summary()
            em = self.emitter.stats()
            logger.info(
                "Frame %d | tracks=%d customers=%d | events_total=%d | buffer=%d",
                self._frame_count,
                ts["confirmed"],
                re["customer_active"],
                em["total_emitted"],
                em["buffer_size"],
            )

    def _zone_event_to_store_events(
        self, ze, track, visitor_id: str
    ) -> list[StoreEvent]:
        """Convert a ZoneEvent to one or more StoreEvents."""
        is_staff = track.is_staff
        events = []

        if ze.event_type == "ENTRY":
            events.append(make_entry_event(
                visitor_id=visitor_id, camera_id=self.camera_id,
                confidence=track.confidence, timestamp=ze.timestamp, is_staff=is_staff,
            ))
        elif ze.event_type == "EXIT":
            events.append(make_exit_event(
                visitor_id=visitor_id, camera_id=self.camera_id,
                confidence=track.confidence, timestamp=ze.timestamp, is_staff=is_staff,
            ))
        elif ze.event_type == "ZONE_ENTER":
            events.append(make_zone_enter_event(
                visitor_id=visitor_id, camera_id=self.camera_id,
                zone_id=ze.zone_id, confidence=track.confidence,
                timestamp=ze.timestamp, is_staff=is_staff,
            ))
        elif ze.event_type == "ZONE_EXIT":
            events.append(make_zone_exit_event(
                visitor_id=visitor_id, camera_id=self.camera_id,
                zone_id=ze.zone_id, dwell_ms=ze.dwell_ms,
                confidence=track.confidence, timestamp=ze.timestamp, is_staff=is_staff,
            ))
        elif ze.event_type == "ZONE_DWELL":
            events.append(make_zone_dwell_event(
                visitor_id=visitor_id, camera_id=self.camera_id,
                zone_id=ze.zone_id, dwell_ms=ze.dwell_ms,
                confidence=track.confidence, timestamp=ze.timestamp, is_staff=is_staff,
            ))
        elif ze.event_type == "BILLING_QUEUE_JOIN":
            events.append(make_billing_join_event(
                visitor_id=visitor_id, camera_id=self.camera_id,
                queue_depth=ze.metadata.get("queue_depth", 0),
                timestamp=ze.timestamp, is_staff=is_staff,
            ))
        elif ze.event_type == "BILLING_QUEUE_ABANDON":
            events.append(make_billing_abandon_event(
                visitor_id=visitor_id, camera_id=self.camera_id,
                dwell_ms=ze.dwell_ms or 0,
                queue_depth=ze.metadata.get("queue_depth", 0),
                timestamp=ze.timestamp, is_staff=is_staff,
            ))

        return events

    def _shutdown(self, signum=None, frame=None) -> None:
        logger.info("Shutdown signal received")
        self._running = False


# ─── CLI ─────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Purplle Store Intelligence — Detection Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m pipeline.run --mock
  python -m pipeline.run --camera CAM_ENTRY_01 --source /data/entry.mp4
  python -m pipeline.run --camera CAM_FLOOR_01 --source rtsp://192.168.1.5/stream1
        """,
    )
    parser.add_argument("--camera",  default="CAM_FLOOR_01",
                        help="Camera ID (must match config.CAMERAS)")
    parser.add_argument("--source",  default=None,
                        help="Video source: file path, RTSP URL, or webcam index")
    parser.add_argument("--mock",    action="store_true",
                        help="Run with simulated detections (no video/model needed)")
    parser.add_argument("--model",   default=YOLO_MODEL_PATH,
                        help="Path to YOLO model weights")
    parser.add_argument("--device",  default=YOLO_DEVICE,
                        help="Inference device: cpu | cuda | mps")
    parser.add_argument("--api",     default="http://localhost:8000",
                        help="Backend API base URL")
    parser.add_argument("--verbose", action="store_true",
                        help="Enable DEBUG logging")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    source = args.source
    if source is not None:
        try:
            source = int(source)   # webcam index
        except ValueError:
            pass                   # file path or RTSP URL

    pipeline = StorePipeline(
        camera_id=args.camera,
        source=source,
        model_path=args.model,
        device=args.device,
        use_mock=args.mock,
        api_base_url=args.api,
    )
    pipeline.run()


if __name__ == "__main__":
    main()

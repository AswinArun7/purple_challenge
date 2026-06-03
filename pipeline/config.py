"""
pipeline/config.py
==================
Central configuration for the Purplle Store Intelligence Detection Pipeline.

All store-specific values (zone polygons, camera URLs, thresholds) live here.
To add a new store, copy this file and update STORE_ID + zone polygon coordinates.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional
import os

# ─── Store Identity ───────────────────────────────────────────────────────────
STORE_ID: str = os.getenv("STORE_ID", "STORE_BLR_002")

# ─── Camera Configuration ─────────────────────────────────────────────────────
@dataclass
class CameraConfig:
    camera_id: str
    camera_type: str          # "entry" | "floor" | "billing"
    source: str               # RTSP URL, local path, or integer (webcam index)
    fps: float = 25.0
    width: int = 1280
    height: int = 720
    enabled: bool = True


CAMERAS: Dict[str, CameraConfig] = {
    "CAM_ENTRY_01": CameraConfig(
        camera_id="CAM_ENTRY_01",
        camera_type="entry",
        source=os.getenv("CAM_ENTRY_01_URL", "rtsp://store-cam/entry"),
    ),
    "CAM_FLOOR_01": CameraConfig(
        camera_id="CAM_FLOOR_01",
        camera_type="floor",
        source=os.getenv("CAM_FLOOR_01_URL", "rtsp://store-cam/floor"),
    ),
    "CAM_BILLING_01": CameraConfig(
        camera_id="CAM_BILLING_01",
        camera_type="billing",
        source=os.getenv("CAM_BILLING_01_URL", "rtsp://store-cam/billing"),
    ),
}

# ─── Zone Polygon Definitions ─────────────────────────────────────────────────
# Coordinates in pixel space for a 1280×720 frame.
# Each zone is a list of (x, y) polygon vertices (clockwise or CCW).
# Adjust these to match the actual store layout calibration.

ZONE_POLYGONS: Dict[str, List[Tuple[int, int]]] = {
    "ENTRANCE": [
        (0, 600), (1280, 600), (1280, 720), (0, 720)
    ],
    "SKINCARE": [
        (0, 0), (400, 0), (400, 360), (0, 360)
    ],
    "MAKEUP": [
        (400, 0), (800, 0), (800, 360), (400, 360)
    ],
    "HAIRCARE": [
        (800, 0), (1280, 0), (1280, 360), (800, 360)
    ],
    "FRAGRANCE": [
        (0, 360), (320, 360), (320, 600), (0, 600)
    ],
    "PERSONAL_CARE": [
        (320, 360), (800, 360), (800, 600), (320, 600)
    ],
    "BILLING": [
        (800, 360), (1280, 360), (1280, 600), (800, 600)
    ],
}

# ─── Virtual Entry/Exit Line ──────────────────────────────────────────────────
# A line segment in the ENTRY camera frame.
# ENTRY is detected when a track crosses from above→below (or left→right).
# Format: [(x1, y1), (x2, y2)]
ENTRY_LINE: List[Tuple[int, int]] = [(0, 590), (1280, 590)]

# Crossing direction vector (perpendicular to line, pointing INTO the store).
# If dot(track_velocity, ENTRY_DIRECTION) > 0 → ENTRY, else EXIT.
# For a horizontal line at y=590, moving downward (increasing y) → ENTRY.
ENTRY_DIRECTION: Tuple[int, int] = (0, 1)   # positive-y = moving into store

# ─── YOLOv11 Detection Config ─────────────────────────────────────────────────
YOLO_MODEL_PATH: str = os.getenv("YOLO_MODEL_PATH", "yolo11n.pt")
YOLO_DEVICE: str = os.getenv("YOLO_DEVICE", "cpu")          # "cpu" | "cuda" | "mps"
YOLO_CONF_THRESHOLD: float = float(os.getenv("YOLO_CONF", "0.25"))   # low threshold — keep all
YOLO_IOU_THRESHOLD: float = float(os.getenv("YOLO_IOU", "0.45"))
PERSON_CLASS_ID: int = 0          # COCO class 0 = person

# ─── ByteTrack Config ─────────────────────────────────────────────────────────
TRACK_MAX_AGE: int = int(os.getenv("TRACK_MAX_AGE", "30"))      # frames before Lost→Dead
TRACK_MIN_HITS: int = int(os.getenv("TRACK_MIN_HITS", "3"))     # hits to confirm
TRACK_IOU_THRESHOLD: float = 0.3

# ─── Re-ID Config ─────────────────────────────────────────────────────────────
REID_SIMILARITY_THRESHOLD: float = 0.78     # cosine sim for re-ID match
REID_BBOX_SIZE_TOLERANCE: float = 0.35      # max ratio diff for bbox size match
REENTRY_WINDOW_SECONDS: int = int(os.getenv("REENTRY_WINDOW_SEC", "300"))  # 5 min
REID_GALLERY_TTL_SECONDS: int = 3600        # purge gallery entries after 1h

# ─── Staff Detection Heuristics ───────────────────────────────────────────────
STAFF_MIN_DURATION_SECONDS: int = int(os.getenv("STAFF_MIN_DURATION", "3600"))  # 1h
STAFF_MIN_ZONE_TRANSITIONS_PER_HOUR: int = 15   # transitions/hr → likely staff
STAFF_REAPPEARANCE_COUNT: int = 5               # seen across ≥5 separate sessions

# ─── Dwell / Zone Event Config ────────────────────────────────────────────────
ZONE_DWELL_EMIT_INTERVAL_SEC: int = int(os.getenv("DWELL_INTERVAL", "30"))
ZONE_ENTER_HOLD_FRAMES: int = 5     # frames inside zone before emitting ZONE_ENTER

# ─── Billing Queue Config ─────────────────────────────────────────────────────
BILLING_QUEUE_ABANDON_SECONDS: int = int(os.getenv("QUEUE_ABANDON_SEC", "60"))
BILLING_ZONE_ID: str = "BILLING"

# ─── Event Emission / API Config ─────────────────────────────────────────────
API_BASE_URL: str = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
EVENTS_INGEST_ENDPOINT: str = "/api/events/ingest"
EVENT_BATCH_SIZE: int = int(os.getenv("EVENT_BATCH_SIZE", "50"))
EVENT_FLUSH_INTERVAL_SEC: float = 5.0
API_RETRY_ATTEMPTS: int = 3
API_RETRY_BACKOFF_SEC: float = 1.0

# ─── Visitor ID Prefix ───────────────────────────────────────────────────────
VISITOR_ID_PREFIX: str = "VIS"

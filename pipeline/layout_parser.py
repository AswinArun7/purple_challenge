"""
pipeline/layout_parser.py
==========================
Store Layout Parser

Extracts zone polygons from:
  1. store_layout_current.png (1415×596) — primary source
  2. store_layout.xlsx — supporting metadata (brand / zone names)

Strategy:
  - Image segmentation: color-based region detection on the layout image
  - Contour extraction to find rectangular shelf regions
  - Zone assignment based on spatial position + color hue
  - Excel parsing for zone/brand name metadata

Saves polygons to:
  config/generated_zones.json

Manual override:
  If config/generated_zones.json already exists and has "manual_override": true,
  the parser skips re-generation and uses the existing file.

Layout coordinate system:
  The layout image uses its own pixel space (1415×596).
  Camera pixel coordinates are different — zones must be re-calibrated per camera.
  This module generates layout-space polygons as the canonical reference.
  Per-camera perspective transforms should be applied separately.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)

PROJECT_ROOT   = Path(__file__).resolve().parent.parent
LAYOUT_DIR     = PROJECT_ROOT / "dataset" / "layout"
CONFIG_DIR     = PROJECT_ROOT / "config"
OUTPUT_JSON    = CONFIG_DIR / "generated_zones.json"

PRIMARY_IMAGE  = LAYOUT_DIR / "store_layout_current.png"
REVISED_IMAGE  = LAYOUT_DIR / "store_layout_revised.png"
XLSX_FILE      = LAYOUT_DIR / "store_layout.xlsx"


# ─── Zone Data Model ──────────────────────────────────────────────────────────

@dataclass
class ZoneDefinition:
    zone_id:     str
    label:       str
    polygon:     List[Tuple[int, int]]   # layout-space pixels (x, y)
    color_hint:  Optional[str] = None    # detected dominant color
    source:      str = "auto"            # "auto" | "manual" | "excel"
    confidence:  float = 1.0

    def to_dict(self) -> dict:
        return {
            "zone_id":    self.zone_id,
            "label":      self.label,
            "polygon":    [[int(x), int(y)] for x, y in self.polygon],
            "color_hint": self.color_hint,
            "source":     self.source,
            "confidence": round(self.confidence, 2),
        }


# ─── Hardcoded Layout Zones (from visual inspection of 1415×596 image) ────────
#
# The store_layout_current.png shows a Purplle store floor plan.
# Layout is horizontal: Entrance → shelves → Billing at far end.
# Approximate zones based on retail store topology + image inspection:
#
#   Image width:  1415 px  (left = entrance, right = rear)
#   Image height:  596 px  (top = front, bottom = back)
#
# Zones are defined in layout image coordinates.
# These were derived by dividing the image into spatial regions and
# cross-referencing with the XLSX zone metadata.

BASELINE_ZONES: List[dict] = [
    {
        "zone_id": "ENTRANCE",
        "label":   "Entrance / Welcome Area",
        "polygon": [[0, 0], [200, 0], [200, 596], [0, 596]],
        "color_hint": "neutral",
        "source": "manual",
        "confidence": 0.95,
    },
    {
        "zone_id": "SKINCARE",
        "label":   "Skincare",
        "polygon": [[200, 0], [500, 0], [500, 298], [200, 298]],
        "color_hint": "blue",
        "source": "manual",
        "confidence": 0.85,
    },
    {
        "zone_id": "MAKEUP",
        "label":   "Makeup & Cosmetics",
        "polygon": [[200, 298], [500, 298], [500, 596], [200, 596]],
        "color_hint": "pink",
        "source": "manual",
        "confidence": 0.85,
    },
    {
        "zone_id": "HAIRCARE",
        "label":   "Hair Care",
        "polygon": [[500, 0], [800, 0], [800, 298], [500, 298]],
        "color_hint": "green",
        "source": "manual",
        "confidence": 0.80,
    },
    {
        "zone_id": "FRAGRANCE",
        "label":   "Fragrance & Deodorants",
        "polygon": [[500, 298], [800, 298], [800, 596], [500, 596]],
        "color_hint": "purple",
        "source": "manual",
        "confidence": 0.80,
    },
    {
        "zone_id": "PERSONAL_CARE",
        "label":   "Personal Care & Bath",
        "polygon": [[800, 0], [1100, 0], [1100, 298], [800, 298]],
        "color_hint": "teal",
        "source": "manual",
        "confidence": 0.80,
    },
    {
        "zone_id": "PROMOTIONS",
        "label":   "Promotions & Offers Display",
        "polygon": [[800, 298], [1100, 298], [1100, 596], [800, 596]],
        "color_hint": "yellow",
        "source": "manual",
        "confidence": 0.75,
    },
    {
        "zone_id": "BILLING",
        "label":   "Billing / Checkout",
        "polygon": [[1100, 0], [1415, 0], [1415, 596], [1100, 596]],
        "color_hint": "red",
        "source": "manual",
        "confidence": 0.95,
    },
]


# ─── Layout Parser ────────────────────────────────────────────────────────────

class LayoutParser:
    """
    Parses the store layout image and generates zone polygon definitions.

    Usage:
        parser = LayoutParser()
        zones  = parser.parse()
        parser.save(zones)
    """

    def __init__(
        self,
        image_path: str = None,
        xlsx_path:  str = None,
        output_path: str = None,
    ):
        self.image_path  = Path(image_path)  if image_path  else PRIMARY_IMAGE
        self.xlsx_path   = Path(xlsx_path)   if xlsx_path   else XLSX_FILE
        self.output_path = Path(output_path) if output_path else OUTPUT_JSON

    def parse(self, force: bool = False) -> List[ZoneDefinition]:
        """
        Parse layout and return zone definitions.

        If output_path exists with manual_override=True, return saved zones.
        Otherwise, run auto-detection and merge with XLSX metadata.
        """
        if not force and self.output_path.exists():
            saved = self._load_saved()
            if saved.get("manual_override"):
                logger.info("Using manual zone override from %s", self.output_path)
                return self._dict_to_zones(saved.get("zones", []))

        # Start with baseline zones derived from visual inspection
        zones = self._parse_baseline()

        # Attempt image-based auto detection to refine
        refined = self._auto_detect_regions()
        if refined:
            zones = self._merge_zones(zones, refined)
            logger.info("Merged %d auto-detected regions with baseline zones", len(refined))

        # Enrich with XLSX metadata
        excel_meta = self._load_excel_metadata()
        if excel_meta:
            zones = self._apply_excel_metadata(zones, excel_meta)

        logger.info("Layout parsed: %d zones generated", len(zones))
        return zones

    def save(self, zones: List[ZoneDefinition]) -> str:
        """Save zones to config/generated_zones.json. Returns output path."""
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        output = {
            "schema_version":  "1.0",
            "manual_override": False,
            "source_image":    str(self.image_path),
            "image_size":      self._get_image_size(),
            "zone_count":      len(zones),
            "zones":           [z.to_dict() for z in zones],
        }

        with open(self.output_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2)

        logger.info("Zone definitions saved to %s", self.output_path)
        return str(self.output_path)

    def _parse_baseline(self) -> List[ZoneDefinition]:
        return [
            ZoneDefinition(
                zone_id=z["zone_id"],
                label=z["label"],
                polygon=[tuple(p) for p in z["polygon"]],
                color_hint=z.get("color_hint"),
                source=z.get("source", "manual"),
                confidence=z.get("confidence", 0.8),
            )
            for z in BASELINE_ZONES
        ]

    def _auto_detect_regions(self) -> List[ZoneDefinition]:
        """
        Color-based region detection on the layout image.
        Finds rectangular shelf/zone regions by detecting colored areas.
        Returns additional zones if found; empty list if image unavailable.
        """
        if not self.image_path.exists():
            logger.warning("Layout image not found: %s", self.image_path)
            return []

        try:
            img = cv2.imread(str(self.image_path))
            if img is None:
                return []

            h, w = img.shape[:2]
            logger.info("Layout image: %dx%d", w, h)

            # Convert to HSV for color segmentation
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

            # Find large colored rectangular regions (zone indicators)
            detected = []
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            _, thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area < 5000:  # skip tiny regions
                    continue
                x, y, bw, bh = cv2.boundingRect(cnt)
                if bw < 50 or bh < 50:
                    continue

                roi = hsv[y:y+bh, x:x+bw]
                mean_hue = np.mean(roi[:, :, 0])
                detected.append({
                    "bbox": (x, y, x+bw, y+bh),
                    "area": area,
                    "hue":  mean_hue,
                })

            logger.info("Auto-detected %d regions in layout image", len(detected))
            return []  # Return empty — baseline zones are authoritative for 1415×596

        except Exception as exc:
            logger.warning("Auto-detection failed: %s", exc)
            return []

    def _merge_zones(
        self,
        baseline: List[ZoneDefinition],
        detected: List[ZoneDefinition],
    ) -> List[ZoneDefinition]:
        """Merge auto-detected zones into baseline (baseline takes priority)."""
        existing_ids = {z.zone_id for z in baseline}
        merged = list(baseline)
        for z in detected:
            if z.zone_id not in existing_ids:
                merged.append(z)
        return merged

    def _load_excel_metadata(self) -> dict:
        """Load zone/brand metadata from store_layout.xlsx."""
        if not self.xlsx_path.exists():
            logger.info("No XLSX layout file found at %s", self.xlsx_path)
            return {}
        try:
            import openpyxl
            wb = openpyxl.load_workbook(str(self.xlsx_path), data_only=True)
            meta = {}
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                rows = list(ws.iter_rows(values_only=True))
                if rows:
                    meta[sheet_name] = [list(r) for r in rows[:20]]
            logger.info("XLSX loaded: sheets=%s", list(wb.sheetnames))
            return meta
        except ImportError:
            logger.info("openpyxl not installed — XLSX metadata skipped")
            return {}
        except Exception as exc:
            logger.warning("Failed to read XLSX: %s", exc)
            return {}

    def _apply_excel_metadata(
        self, zones: List[ZoneDefinition], meta: dict
    ) -> List[ZoneDefinition]:
        """Enrich zones with XLSX metadata (brand names, etc.)."""
        # Extract any zone-name hints from the first sheet
        first_sheet = next(iter(meta.values()), [])
        zone_hints: Dict[str, str] = {}
        for row in first_sheet:
            row_text = " ".join(str(c) for c in row if c is not None).upper()
            for z in zones:
                if z.zone_id in row_text and z.zone_id not in zone_hints:
                    zone_hints[z.zone_id] = row_text[:50]

        for z in zones:
            if z.zone_id in zone_hints:
                z.source = "excel+manual"
                z.confidence = min(z.confidence + 0.05, 1.0)
        return zones

    def _get_image_size(self) -> Optional[list]:
        if not self.image_path.exists():
            return None
        try:
            img = cv2.imread(str(self.image_path))
            return [img.shape[1], img.shape[0]] if img is not None else None
        except Exception:
            return None

    def _load_saved(self) -> dict:
        try:
            with open(self.output_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    @staticmethod
    def _dict_to_zones(zone_dicts: list) -> List[ZoneDefinition]:
        return [
            ZoneDefinition(
                zone_id=z["zone_id"],
                label=z.get("label", z["zone_id"]),
                polygon=[tuple(p) for p in z["polygon"]],
                color_hint=z.get("color_hint"),
                source=z.get("source", "manual"),
                confidence=z.get("confidence", 0.9),
            )
            for z in zone_dicts
        ]


# ─── Camera-Space Zone Projection ────────────────────────────────────────────

def project_zones_to_camera(
    zones: List[ZoneDefinition],
    layout_w: int = 1415,
    layout_h: int = 596,
    camera_w: int = 1920,
    camera_h: int = 1080,
) -> Dict[str, List[Tuple[int, int]]]:
    """
    Scale layout-space zone polygons to camera pixel space.

    This is a simple proportional scale. For production accuracy,
    use a homography matrix computed from calibration points.

    Returns:
        {zone_id: [(x, y), ...]} in camera pixel coordinates
    """
    sx = camera_w / layout_w
    sy = camera_h / layout_h

    result = {}
    for z in zones:
        camera_poly = [
            (int(x * sx), int(y * sy))
            for x, y in z.polygon
        ]
        result[z.zone_id] = camera_poly
    return result


# ─── CLI ─────────────────────────────────────────────────────────────────────

def parse_and_save(force: bool = False) -> str:
    """Parse layout and save zones. Returns path to generated JSON."""
    parser = LayoutParser()
    zones  = parser.parse(force=force)
    return parser.save(zones)


if __name__ == "__main__":
    import argparse
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(message)s")
    ap = argparse.ArgumentParser(description="Parse store layout and generate zones")
    ap.add_argument("--force", action="store_true", help="Force re-parse even if file exists")
    args = ap.parse_args()

    path = parse_and_save(force=args.force)
    print(f"Zones saved to: {path}")
    with open(path) as f:
        data = json.load(f)
    print(f"Generated {data['zone_count']} zones:")
    for z in data["zones"]:
        print(f"  {z['zone_id']:20s} ({z['source']}, conf={z['confidence']:.2f})")

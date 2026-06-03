"""
pipeline/dataset_loader.py
===========================
Dataset Discovery & Validation Layer

Discovers and validates all Purplle challenge dataset resources:
  - CCTV video files (dataset/videos/)
  - Store layout files (dataset/layout/)
  - POS transaction CSV (dataset/pos/)

Outputs a structured DatasetManifest with validation status.
"""

from __future__ import annotations

import csv
import json
import logging
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# ─── Defaults ─────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR  = PROJECT_ROOT / "dataset"
VIDEOS_DIR   = DATASET_DIR / "videos"
LAYOUT_DIR   = DATASET_DIR / "layout"
POS_DIR      = DATASET_DIR / "pos"

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mkv", ".mov", ".ts"}

# Camera heuristic: basename contains these → camera type
CAMERA_TYPE_HINTS: Dict[str, str] = {
    "entry":   "entry",
    "exit":    "exit",
    "floor":   "floor",
    "zone":    "floor",    # dataset_new: "zone" cameras are floor/zone cameras
    "billing": "billing",
    "cam1":    "entry",    # Purplle dataset: cam1 = entry / entrance
    "cam2":    "floor",
    "cam3":    "floor",
    "cam4":    "billing",
    "cam5":    "floor",
}


# ─── Data Classes ─────────────────────────────────────────────────────────────

@dataclass
class VideoInfo:
    camera_id:   str
    camera_type: str
    path:        str
    size_mb:     float
    fps:         float
    width:       int
    height:      int
    frame_count: int
    duration_sec: float
    valid:       bool
    error:       Optional[str] = None

    @property
    def duration_min(self) -> float:
        return round(self.duration_sec / 60, 2)

    def to_dict(self) -> dict:
        return {
            "camera_id":   self.camera_id,
            "camera_type": self.camera_type,
            "path":        self.path,
            "size_mb":     self.size_mb,
            "fps":         self.fps,
            "resolution":  f"{self.width}x{self.height}",
            "frame_count": self.frame_count,
            "duration_sec": round(self.duration_sec, 1),
            "duration_min": self.duration_min,
            "valid":       self.valid,
            "error":       self.error,
        }


@dataclass
class POSInfo:
    path:              str
    row_count:         int
    unique_orders:     int
    unique_dates:      List[str]
    time_range:        str
    total_revenue_inr: float
    categories:        Dict[str, int]
    columns:           List[str]
    valid:             bool
    error:             Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "path":              self.path,
            "row_count":         self.row_count,
            "unique_orders":     self.unique_orders,
            "unique_dates":      self.unique_dates,
            "time_range":        self.time_range,
            "total_revenue_inr": round(self.total_revenue_inr, 2),
            "categories":        self.categories,
            "columns":           self.columns,
            "valid":             self.valid,
            "error":             self.error,
        }


@dataclass
class LayoutInfo:
    files:         List[str]
    primary_image: Optional[str]
    xlsx_file:     Optional[str]
    image_size:    Optional[tuple]
    valid:         bool
    error:         Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "files":         self.files,
            "primary_image": self.primary_image,
            "xlsx_file":     self.xlsx_file,
            "image_size":    list(self.image_size) if self.image_size else None,
            "valid":         self.valid,
            "error":         self.error,
        }


@dataclass
class DatasetManifest:
    videos:       List[VideoInfo]
    layout:       LayoutInfo
    pos:          POSInfo
    status:       str     # "valid" | "partial" | "invalid"
    warnings:     List[str] = field(default_factory=list)
    errors:       List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "videos":      [v.to_dict() for v in self.videos],
            "layout":      self.layout.to_dict(),
            "pos":         self.pos.to_dict(),
            "status":      self.status,
            "warnings":    self.warnings,
            "errors":      self.errors,
            "summary": {
                "total_cameras":       len(self.videos),
                "valid_cameras":       sum(1 for v in self.videos if v.valid),
                "total_duration_min":  round(sum(v.duration_min for v in self.videos), 1),
                "total_video_mb":      round(sum(v.size_mb for v in self.videos), 1),
                "pos_transactions":    self.pos.row_count,
                "pos_unique_orders":   self.pos.unique_orders,
                "layout_available":    self.layout.valid,
            },
        }


# ─── Loader ──────────────────────────────────────────────────────────────────

class DatasetLoader:
    """
    Discovers and validates the Purplle dataset.

    Usage:
        loader = DatasetLoader()
        manifest = loader.load()
        print(json.dumps(manifest.to_dict(), indent=2))
    """

    def __init__(
        self,
        dataset_dir: str = None,
        videos_dir:  str = None,
        layout_dir:  str = None,
        pos_dir:     str = None,
    ):
        self.dataset_dir = Path(dataset_dir) if dataset_dir else DATASET_DIR
        self.videos_dir  = Path(videos_dir)  if videos_dir  else VIDEOS_DIR
        self.layout_dir  = Path(layout_dir)  if layout_dir  else LAYOUT_DIR
        self.pos_dir     = Path(pos_dir)     if pos_dir     else POS_DIR

    def load(self) -> DatasetManifest:
        """
        Discover and validate all dataset resources.
        Returns DatasetManifest with status "valid", "partial", or "invalid".
        """
        warnings: List[str] = []
        errors:   List[str] = []

        videos = self._load_videos(warnings, errors)
        layout = self._load_layout(warnings, errors)
        pos    = self._load_pos(warnings, errors)

        # Determine overall status
        valid_cams = sum(1 for v in videos if v.valid)
        if valid_cams == 0 and not pos.valid:
            status = "invalid"
        elif errors:
            status = "partial"
        else:
            status = "valid"

        manifest = DatasetManifest(
            videos=videos,
            layout=layout,
            pos=pos,
            status=status,
            warnings=warnings,
            errors=errors,
        )

        logger.info(
            "Dataset loaded: %d cameras, pos=%s, layout=%s, status=%s",
            valid_cams, pos.valid, layout.valid, status,
        )
        return manifest

    # ── Video Discovery ───────────────────────────────────────────────────────

    def _load_videos(
        self, warnings: List[str], errors: List[str]
    ) -> List[VideoInfo]:
        if not self.videos_dir.exists():
            errors.append(f"Videos directory not found: {self.videos_dir}")
            return []

        video_files = sorted([
            f for f in self.videos_dir.iterdir()
            if f.suffix.lower() in VIDEO_EXTENSIONS
        ])

        if not video_files:
            errors.append(f"No video files found in {self.videos_dir}")
            return []

        videos: List[VideoInfo] = []
        for vf in video_files:
            info = self._probe_video(vf, warnings)
            videos.append(info)

        # Warn if no entry camera
        types = {v.camera_type for v in videos if v.valid}
        if "entry" not in types:
            warnings.append(
                "No entry camera identified. Line-crossing entry detection disabled. "
                "Assign entry camera in config.py CAMERAS."
            )

        return videos

    def _probe_video(self, path: Path, warnings: List[str]) -> VideoInfo:
        """Probe video file with OpenCV."""
        basename = path.stem.lower()
        camera_id = path.stem.upper()

        # Infer camera type from filename
        camera_type = "floor"  # default
        for hint, ctype in CAMERA_TYPE_HINTS.items():
            if hint in basename:
                camera_type = ctype
                break

        size_mb = round(path.stat().st_size / 1e6, 2)

        try:
            import cv2
            cap = cv2.VideoCapture(str(path))
            if not cap.isOpened():
                cap.release()
                return VideoInfo(
                    camera_id=camera_id, camera_type=camera_type,
                    path=str(path), size_mb=size_mb,
                    fps=0, width=0, height=0, frame_count=0, duration_sec=0,
                    valid=False, error="Cannot open video",
                )

            fps         = cap.get(cv2.CAP_PROP_FPS) or 25.0
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            width       = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height      = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            duration    = frame_count / fps if fps else 0
            cap.release()

            if duration < 5:
                warnings.append(f"{camera_id}: Very short video ({duration:.1f}s)")

            return VideoInfo(
                camera_id=camera_id, camera_type=camera_type,
                path=str(path), size_mb=size_mb,
                fps=round(fps, 2), width=width, height=height,
                frame_count=frame_count, duration_sec=round(duration, 2),
                valid=True,
            )

        except ImportError:
            return VideoInfo(
                camera_id=camera_id, camera_type=camera_type,
                path=str(path), size_mb=size_mb,
                fps=0, width=0, height=0, frame_count=0, duration_sec=0,
                valid=False, error="OpenCV not installed",
            )
        except Exception as exc:
            return VideoInfo(
                camera_id=camera_id, camera_type=camera_type,
                path=str(path), size_mb=size_mb,
                fps=0, width=0, height=0, frame_count=0, duration_sec=0,
                valid=False, error=str(exc),
            )

    # ── Layout Discovery ──────────────────────────────────────────────────────

    def _load_layout(
        self, warnings: List[str], errors: List[str]
    ) -> LayoutInfo:
        if not self.layout_dir.exists():
            errors.append(f"Layout directory not found: {self.layout_dir}")
            return LayoutInfo(files=[], primary_image=None, xlsx_file=None,
                              image_size=None, valid=False, error="Directory missing")

        all_files = [str(f) for f in sorted(self.layout_dir.iterdir()) if f.is_file()]

        primary_image = None
        xlsx_file     = None
        image_size    = None

        for f in self.layout_dir.iterdir():
            name = f.name.lower()
            if "current" in name and f.suffix.lower() == ".png":
                primary_image = str(f)
            elif f.suffix.lower() == ".xlsx":
                xlsx_file = str(f)

        # Fallback: any PNG
        if primary_image is None:
            for f in self.layout_dir.iterdir():
                if f.suffix.lower() in (".png", ".jpg", ".jpeg"):
                    primary_image = str(f)
                    break

        # Probe image size
        if primary_image:
            try:
                import cv2
                img = cv2.imread(primary_image)
                if img is not None:
                    image_size = (img.shape[1], img.shape[0])  # (width, height)
            except Exception:
                warnings.append("Could not read layout image dimensions")

        if not primary_image:
            errors.append("No layout image found in dataset/layout/")

        return LayoutInfo(
            files=all_files,
            primary_image=primary_image,
            xlsx_file=xlsx_file,
            image_size=image_size,
            valid=primary_image is not None,
        )

    # ── POS Discovery ─────────────────────────────────────────────────────────

    def _load_pos(
        self, warnings: List[str], errors: List[str]
    ) -> POSInfo:
        # Find CSV file
        csv_path = None
        if self.pos_dir.exists():
            for f in self.pos_dir.iterdir():
                if f.suffix.lower() == ".csv":
                    csv_path = f
                    break

        if csv_path is None:
            errors.append("POS CSV not found in dataset/pos/")
            return POSInfo(
                path="", row_count=0, unique_orders=0, unique_dates=[],
                time_range="", total_revenue_inr=0, categories={},
                columns=[], valid=False, error="File missing",
            )

        try:
            rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))
            if not rows:
                return POSInfo(
                    path=str(csv_path), row_count=0, unique_orders=0,
                    unique_dates=[], time_range="", total_revenue_inr=0,
                    categories={}, columns=[], valid=False, error="Empty CSV",
                )

            columns       = list(rows[0].keys())
            unique_dates  = sorted(set(r.get("order_date", "") for r in rows))
            order_ids     = set(r.get("order_id","") or r.get("invoice_number","") for r in rows)
            times         = sorted(set(r.get("order_time","") for r in rows if r.get("order_time","")))
            time_range    = f"{times[0]} - {times[-1]}" if times else "N/A"

            # Revenue
            total_rev = 0.0
            for r in rows:
                try:
                    total_rev += float(r.get("total_amount", 0) or 0)
                except (ValueError, TypeError):
                    pass

            # Categories
            from collections import Counter
            dep_col = "dep_name" if "dep_name" in columns else "sub_category"
            categories = dict(Counter(r.get(dep_col, "unknown") for r in rows))

            return POSInfo(
                path=str(csv_path),
                row_count=len(rows),
                unique_orders=len(order_ids),
                unique_dates=unique_dates,
                time_range=time_range,
                total_revenue_inr=total_rev,
                categories=categories,
                columns=columns,
                valid=True,
            )

        except Exception as exc:
            errors.append(f"Failed to parse POS CSV: {exc}")
            return POSInfo(
                path=str(csv_path), row_count=0, unique_orders=0,
                unique_dates=[], time_range="", total_revenue_inr=0,
                categories={}, columns=[], valid=False, error=str(exc),
            )


# ─── CLI helper ───────────────────────────────────────────────────────────────

def load_dataset(dataset_dir: str = None) -> DatasetManifest:
    """Convenience function — load and return manifest."""
    return DatasetLoader(dataset_dir=dataset_dir).load()

# ─── Multi‑Store Dataset Loader ──────────────────────────────────────────────────────

class MultiStoreDatasetLoader:
    """Handles discovery of multiple store datasets under `dataset_new/stores/`.
    Provides a `load_store(store_id)` method that returns a ``DatasetManifest`` for the
    specified store (e.g., ``"STORE_A"`` or ``"STORE_B"``). The original ``DatasetLoader``
    remains unchanged for backward compatibility.
    """

    def __init__(self, base_dir: str = None):
        # Base directory defaults to the project ``dataset_new`` folder.
        self.base_dir = Path(base_dir) if base_dir else (PROJECT_ROOT / "dataset_new")
        self.stores_dir = self.base_dir / "stores"
        if not self.stores_dir.exists():
            raise FileNotFoundError(f"Stores directory not found: {self.stores_dir}")
        # Discover available store IDs (folder names).
        self.store_ids = [p.name for p in self.stores_dir.iterdir() if p.is_dir()]
        logger.info("Discovered stores: %s", self.store_ids)

    def get_store_ids(self):
        """Return list of discovered store identifiers."""
        return self.store_ids

    def load_store(self, store_id: str) -> DatasetManifest:
        """Load a specific store's dataset manifest.
        ``store_id`` must match one of the discovered store folder names.
        """
        if store_id not in self.store_ids:
            raise ValueError(f"Store '{store_id}' not found in {self.stores_dir}")
        store_dir = self.stores_dir / store_id
        # For a store-specific dataset, videos and layout are directly in the store_dir.
        # POS is shared in the base_dir / "pos"
        loader = DatasetLoader(
            dataset_dir=str(store_dir),
            videos_dir=str(store_dir),
            layout_dir=str(store_dir),
            pos_dir=str(self.base_dir / "pos"),
        )
        return loader.load()



if __name__ == "__main__":
    import json
    logging.basicConfig(level=logging.INFO)
    manifest = load_dataset()
    print(json.dumps(manifest.to_dict(), indent=2))

"""
backend/app/services/heatmap_engine.py
========================================
Zone Heatmap Engine

Computes per-zone analytics from sessions:
  - Visit frequency (how often each zone is visited)
  - Average dwell time (from ZONE_DWELL / ZONE_EXIT dwell_ms values)
  - Engagement score (0–100 normalized)
  - Data confidence flag (LOW if < 20 sessions)

Output per zone:
  {
    "zone_id":          "SKINCARE",
    "visit_count":       87,
    "avg_dwell_sec":     142.3,
    "peak_hour":         "14:00",
    "engagement_score":  78,
    "color":             "#7c3aed",
    "intensity":         0.78,
    "data_confidence":   "HIGH"
  }

Intensity = normalized visit_count in [0, 1] across all zones.
Engagement score = weighted combination of visit_count + avg_dwell.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

from app.services.session_engine import SessionRecord, get_all_events, _parse_ts

logger = logging.getLogger(__name__)

LOW_CONFIDENCE_THRESHOLD = 20   # fewer than 20 sessions → LOW confidence

ZONE_COLORS: Dict[str, str] = {
    "ENTRANCE":      "#6366f1",
    "SKINCARE":      "#8b5cf6",
    "MAKEUP":        "#ec4899",
    "HAIRCARE":      "#06b6d4",
    "FRAGRANCE":     "#f59e0b",
    "PERSONAL_CARE": "#10b981",
    "BILLING":       "#ef4444",
}
DEFAULT_COLOR = "#7c3aed"


@dataclass
class ZoneHeatmapEntry:
    zone_id:          str
    visit_count:      int   = 0
    total_dwell_ms:   int   = 0
    dwell_samples:    int   = 0
    peak_hour_counts: Dict[int, int] = None   # hour → visit count

    def __post_init__(self):
        if self.peak_hour_counts is None:
            self.peak_hour_counts = {}

    def add_visit(self, hour: int) -> None:
        self.visit_count += 1
        self.peak_hour_counts[hour] = self.peak_hour_counts.get(hour, 0) + 1

    def add_dwell(self, dwell_ms: int) -> None:
        self.total_dwell_ms += dwell_ms
        self.dwell_samples  += 1

    @property
    def avg_dwell_sec(self) -> float:
        if self.dwell_samples == 0:
            return 0.0
        return round(self.total_dwell_ms / self.dwell_samples / 1000, 1)

    @property
    def peak_hour(self) -> str:
        if not self.peak_hour_counts:
            return "N/A"
        h = max(self.peak_hour_counts, key=lambda k: self.peak_hour_counts[k])
        return f"{h:02d}:00"


class HeatmapEngine:
    """
    Computes zone heatmap from visitor sessions and raw events.

    Two data sources:
      1. sessions → zone_dwell_ms (from ZONE_EXIT/ZONE_DWELL events)
      2. raw events → per-zone entry timestamps for peak-hour calculation
    """

    def compute(
        self,
        sessions: List[SessionRecord],
        store_id: str = "STORE_BLR_002",
    ) -> dict:
        """
        Compute full heatmap analytics.
        Returns the complete heatmap response body.
        """
        # ── Accumulate per-zone stats from sessions ─────────────────────────
        zone_data: Dict[str, ZoneHeatmapEntry] = {}

        for session in sessions:
            hour = session.session_start.hour
            for zone in session.zones_visited:
                if zone not in zone_data:
                    zone_data[zone] = ZoneHeatmapEntry(zone_id=zone)
                zone_data[zone].add_visit(hour)

            for zone, dwell_ms in session.zone_dwell_ms.items():
                if zone not in zone_data:
                    zone_data[zone] = ZoneHeatmapEntry(zone_id=zone)
                zone_data[zone].add_dwell(dwell_ms)

        # Also accumulate dwell from raw events (ZONE_DWELL type)
        for event in get_all_events():
            if event.event_type.upper() == "ZONE_DWELL" and event.zone_id and event.dwell_ms:
                z = event.zone_id
                if z not in zone_data:
                    zone_data[z] = ZoneHeatmapEntry(zone_id=z)
                zone_data[z].add_dwell(event.dwell_ms)

        # ── Normalization ─────────────────────────────────────────────────────
        max_visits = max((z.visit_count for z in zone_data.values()), default=1)
        max_dwell  = max((z.avg_dwell_sec for z in zone_data.values()), default=1.0)

        n_sessions = len(sessions)
        confidence = "LOW" if n_sessions < LOW_CONFIDENCE_THRESHOLD else "HIGH"

        zones_output = []
        for zone_id in sorted(zone_data.keys()):
            z = zone_data[zone_id]
            intensity = z.visit_count / max(max_visits, 1)
            # Engagement: 60% visit frequency + 40% dwell contribution
            dwell_norm = z.avg_dwell_sec / max(max_dwell, 1.0)
            engagement_score = round((intensity * 60 + dwell_norm * 40))
            engagement_score = max(0, min(100, engagement_score))

            zones_output.append({
                "zone_id":          zone_id,
                "visit_count":      z.visit_count,
                "avg_dwell_sec":    z.avg_dwell_sec,
                "peak_hour":        z.peak_hour,
                "engagement_score": engagement_score,
                "intensity":        round(intensity, 3),
                "color":            ZONE_COLORS.get(zone_id, DEFAULT_COLOR),
                "data_confidence":  confidence,
            })

        # Sort by engagement_score descending
        zones_output.sort(key=lambda x: x["engagement_score"], reverse=True)

        # Most visited ranking
        most_visited = sorted(
            [{"zone": z.zone_id, "count": z.visit_count,
              "color": ZONE_COLORS.get(z.zone_id, DEFAULT_COLOR)}
             for z in zone_data.values()],
            key=lambda x: x["count"], reverse=True,
        )[:5]

        return {
            "store_id":        store_id,
            "total_sessions":  n_sessions,
            "data_confidence": confidence,
            "zones":           zones_output,
            "most_visited":    most_visited,
            "engagement_by_zone": [
                {
                    "zone":             z["zone_id"],
                    "visits":           z["visit_count"],
                    "avg_dwell":        z["avg_dwell_sec"],
                    "peak_hour":        z["peak_hour"],
                    "engagement_score": z["engagement_score"],
                }
                for z in zones_output
            ],
        }


# ─── Singleton ────────────────────────────────────────────────────────────────
_heatmap_engine = HeatmapEngine()


def get_heatmap_engine() -> HeatmapEngine:
    return _heatmap_engine

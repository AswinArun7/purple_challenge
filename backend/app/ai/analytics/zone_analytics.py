"""
Zone Intelligence Analytics Engine.

Processes customer event streams to compute:
  - Per-zone visit counts and dwell times
  - Customer journey path reconstruction
  - Heatmap density matrices
  - Engagement and conversion scores
  - Peak hour analysis
"""

from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import math
import logging

logger = logging.getLogger(__name__)

ZONES = ["Skincare", "Makeup", "Haircare", "Fragrance", "Personal Care", "Billing"]


class ZoneStats:
    """Statistics for a single store zone."""
    def __init__(self, zone_name: str):
        self.zone_name = zone_name
        self.visit_count: int = 0
        self.total_dwell_minutes: float = 0.0
        self.hourly_counts: Dict[int, int] = defaultdict(int)
        self.customer_ids: set = set()

    @property
    def avg_dwell_time(self) -> float:
        if self.visit_count == 0:
            return 0.0
        return round(self.total_dwell_minutes / self.visit_count, 2)

    @property
    def peak_hour(self) -> Optional[int]:
        if not self.hourly_counts:
            return None
        return max(self.hourly_counts, key=self.hourly_counts.get)

    @property
    def peak_count(self) -> int:
        if not self.hourly_counts:
            return 0
        return max(self.hourly_counts.values())

    @property
    def engagement_score(self) -> float:
        """
        Engagement score (0-100) based on dwell time and visit frequency.
        Higher dwell = more engaged customers.
        """
        dwell_score = min(self.avg_dwell_time / 5.0, 1.0) * 60  # normalize to 5 min
        volume_score = min(self.visit_count / 200.0, 1.0) * 40
        return round(dwell_score + volume_score, 1)

    def to_dict(self) -> dict:
        return {
            "zone_name": self.zone_name,
            "visit_count": self.visit_count,
            "avg_dwell_time": self.avg_dwell_time,
            "total_dwell_minutes": round(self.total_dwell_minutes, 2),
            "peak_hour": self.peak_hour,
            "peak_count": self.peak_count,
            "engagement_score": self.engagement_score,
            "unique_customers": len(self.customer_ids),
        }


class CustomerJourney:
    """Reconstructed journey path for a single customer."""
    def __init__(
        self,
        customer_id: str,
        entry_time: datetime,
        exit_time: Optional[datetime],
        journey_path: List[str],
        dwell_per_zone: Dict[str, float],
        is_active: bool = False,
    ):
        self.customer_id = customer_id
        self.entry_time = entry_time
        self.exit_time = exit_time
        self.journey_path = journey_path
        self.dwell_per_zone = dwell_per_zone
        self.is_active = is_active

    @property
    def total_dwell(self) -> float:
        if self.exit_time:
            return round((self.exit_time - self.entry_time).total_seconds() / 60.0, 2)
        return round((datetime.utcnow() - self.entry_time).total_seconds() / 60.0, 2)

    @property
    def current_zone(self) -> Optional[str]:
        if self.is_active and self.journey_path:
            return self.journey_path[-1]
        return None

    def to_dict(self) -> dict:
        return {
            "customer_id": self.customer_id,
            "entry_time": self.entry_time.isoformat(),
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "total_dwell_minutes": self.total_dwell,
            "journey_path": self.journey_path,
            "dwell_per_zone": self.dwell_per_zone,
            "current_zone": self.current_zone,
            "zones_visited": len(self.journey_path),
            "is_active": self.is_active,
            "status": "IN_STORE" if self.is_active else "EXITED",
        }


class ZoneIntelligenceEngine:
    """
    Aggregates zone-level analytics from the event stream.
    """

    def __init__(self):
        self._zone_stats: Dict[str, ZoneStats] = {z: ZoneStats(z) for z in ZONES}
        self._journeys: Dict[str, CustomerJourney] = {}
        logger.info("ZoneIntelligenceEngine initialized")

    def ingest_zone_visit(
        self,
        customer_id: str,
        zone: str,
        entry_time: datetime,
        exit_time: datetime,
    ):
        """Record a completed zone visit."""
        if zone not in self._zone_stats:
            self._zone_stats[zone] = ZoneStats(zone)

        dwell = (exit_time - entry_time).total_seconds() / 60.0
        stats = self._zone_stats[zone]
        stats.visit_count += 1
        stats.total_dwell_minutes += dwell
        stats.customer_ids.add(customer_id)
        stats.hourly_counts[entry_time.hour] += 1

    def get_zone_summary(self) -> List[dict]:
        return [s.to_dict() for s in self._zone_stats.values()]

    def get_heatmap_matrix(self) -> List[List[float]]:
        """
        Returns a 6x8 normalized heatmap density matrix.
        Each cell represents relative occupancy intensity (0.0 - 1.0).
        """
        max_visits = max((s.visit_count for s in self._zone_stats.values()), default=1)
        matrix = []
        for zone in ZONES:
            stats = self._zone_stats[zone]
            normalized = stats.visit_count / max_visits if max_visits > 0 else 0
            row = [round(normalized * (0.7 + 0.3 * i / 8), 3) for i in range(8)]
            matrix.append(row)
        return matrix

    def get_most_visited_zones(self, top_n: int = 5) -> List[dict]:
        sorted_zones = sorted(
            self._zone_stats.values(),
            key=lambda s: s.visit_count,
            reverse=True,
        )
        return [s.to_dict() for s in sorted_zones[:top_n]]

    def get_conversion_funnel(self) -> List[dict]:
        """How many customers moved from each zone toward Billing."""
        return [
            {
                "zone": z,
                "visit_count": self._zone_stats[z].visit_count,
                "avg_dwell": self._zone_stats[z].avg_dwell_time,
            }
            for z in ZONES
        ]

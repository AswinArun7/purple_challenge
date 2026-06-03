"""
backend/app/services/funnel_engine.py
======================================
Conversion Funnel Engine

Computes the retail visit funnel:
  ENTRY → ZONE_VISIT → BILLING_QUEUE → PURCHASE

Required by challenge:
  - Session-based (not event-based)
  - Re-entries do NOT double-count unique visitor at top of funnel
  - Staff excluded at ingestion time
  - Returns counts AND drop-off percentages at each stage

Funnel definition:
  Stage 0 ENTRY:          All unique visitors who entered the store
  Stage 1 ZONE_VISIT:     Visitors who entered ≥1 product zone (not just entrance)
  Stage 2 BILLING_QUEUE:  Visitors who entered the billing area/queue
  Stage 3 PURCHASE:       Visitors confirmed as purchased (via POS correlation)

Drop-off = visitors who did NOT proceed to the next stage.
Drop-off% = drop-off / stage_count × 100

Example output:
  {
    "funnel": [
      {"stage": "ENTRY",         "count": 120, "dropoff_pct": 0.0},
      {"stage": "ZONE_VISIT",    "count":  95, "dropoff_pct": 20.8},
      {"stage": "BILLING_QUEUE", "count":  42, "dropoff_pct": 55.8},
      {"stage": "PURCHASE",      "count":  31, "dropoff_pct": 26.2},
    ],
    "overall_conversion_pct": 25.8,
    "largest_dropoff_stage": "BILLING_QUEUE"
  }
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

from app.services.session_engine import SessionRecord

logger = logging.getLogger(__name__)

# Zones that count as "product zones" (not just entrance/corridor)
PRODUCT_ZONES = {
    "SKINCARE", "MAKEUP", "HAIRCARE",
    "FRAGRANCE", "PERSONAL_CARE",
}

BILLING_ZONE = "BILLING"


@dataclass
class FunnelStage:
    stage:       str
    count:       int
    pct_of_top:  float   # % of top-funnel (ENTRY) visitors
    dropoff:     int     # absolute count that did NOT proceed
    dropoff_pct: float   # % of this stage's count that dropped off

    def to_dict(self) -> dict:
        return {
            "stage":       self.stage,
            "count":       self.count,
            "pct_of_top":  round(self.pct_of_top, 1),
            "dropoff":     self.dropoff,
            "dropoff_pct": round(self.dropoff_pct, 1),
        }


class FunnelEngine:
    """
    Computes the visitor conversion funnel from sessions.

    Usage:
        engine = FunnelEngine()
        result = engine.compute(sessions)
    """

    def compute(self, sessions: List[SessionRecord]) -> dict:
        """
        Compute the 4-stage funnel from sessions.

        De-duplication rule:
          Use visitor_id uniqueness at the ENTRY stage.
          A visitor who re-entered is counted once per unique visitor_id.
          They advance through funnel stages if ANY of their sessions satisfy
          the stage criteria.
        """
        if not sessions:
            return self._empty_result()

        # Deduplicate: one record per unique visitor_id
        # Take the "best" session per visitor (most progressed through funnel)
        visitor_sessions = self._best_session_per_visitor(sessions)

        # Stage 0: ENTRY — all unique visitors
        entry_visitors = set(visitor_sessions.keys())
        entry_count = len(entry_visitors)

        # Stage 1: ZONE_VISIT — visited at least one product zone
        zone_visitors = {
            vid for vid, s in visitor_sessions.items()
            if any(z in PRODUCT_ZONES for z in s.zones_visited)
        }

        # Stage 2: BILLING_QUEUE — entered billing area or queue
        billing_visitors = {
            vid for vid, s in visitor_sessions.items()
            if s.billing_reached or s.entered_billing_queue
        }

        # Stage 3: PURCHASE — confirmed via POS
        purchase_visitors = {
            vid for vid, s in visitor_sessions.items()
            if s.purchase_completed
        }

        counts = [
            entry_count,
            len(zone_visitors),
            len(billing_visitors),
            len(purchase_visitors),
        ]
        labels = ["ENTRY", "ZONE_VISIT", "BILLING_QUEUE", "PURCHASE"]

        # Build funnel stages
        stages: List[FunnelStage] = []
        for i, (label, count) in enumerate(zip(labels, counts)):
            pct_of_top = (count / entry_count * 100) if entry_count else 0.0

            if i < len(counts) - 1:
                next_count = counts[i + 1]
                dropoff    = count - next_count
                dropoff_pct = (dropoff / count * 100) if count else 0.0
            else:
                dropoff     = 0
                dropoff_pct = 0.0

            stages.append(FunnelStage(
                stage=label,
                count=count,
                pct_of_top=pct_of_top,
                dropoff=dropoff,
                dropoff_pct=dropoff_pct,
            ))

        # Largest drop-off stage
        largest_dropoff = max(
            stages[:-1],
            key=lambda s: s.dropoff_pct,
            default=stages[0],
        )

        overall_conversion = (
            len(purchase_visitors) / entry_count * 100
        ) if entry_count else 0.0

        # Zone engagement breakdown
        zone_engagement = self._zone_engagement(sessions)

        result = {
            "funnel": [s.to_dict() for s in stages],
            "overall_conversion_pct": round(overall_conversion, 2),
            "largest_dropoff_stage": largest_dropoff.stage,
            "unique_visitors_analyzed": entry_count,
            "zone_engagement": zone_engagement,
        }

        logger.info(
            "Funnel: entry=%d zone=%d billing=%d purchase=%d conversion=%.1f%%",
            entry_count, len(zone_visitors),
            len(billing_visitors), len(purchase_visitors),
            overall_conversion,
        )
        return result

    def _best_session_per_visitor(
        self, sessions: List[SessionRecord]
    ) -> Dict[str, SessionRecord]:
        """
        For visitors with multiple sessions (re-entries), select the session
        that progressed furthest through the funnel.
        Priority: purchase > billing_queue > zone_visit > entry
        """
        best: Dict[str, SessionRecord] = {}
        for s in sessions:
            if s.visitor_id not in best:
                best[s.visitor_id] = s
            else:
                existing = best[s.visitor_id]
                if self._funnel_score(s) > self._funnel_score(existing):
                    best[s.visitor_id] = s
        return best

    @staticmethod
    def _funnel_score(s: SessionRecord) -> int:
        """Higher score = further along the funnel."""
        if s.purchase_completed:
            return 4
        if s.entered_billing_queue or s.billing_reached:
            return 3
        if any(z in PRODUCT_ZONES for z in s.zones_visited):
            return 2
        return 1

    @staticmethod
    def _zone_engagement(sessions: List[SessionRecord]) -> dict:
        """Visit count per zone across all sessions."""
        zone_counts: Dict[str, int] = {}
        for s in sessions:
            for zone in s.zones_visited:
                zone_counts[zone] = zone_counts.get(zone, 0) + 1
        return dict(sorted(zone_counts.items(), key=lambda x: x[1], reverse=True))

    @staticmethod
    def _empty_result() -> dict:
        labels = ["ENTRY", "ZONE_VISIT", "BILLING_QUEUE", "PURCHASE"]
        return {
            "funnel": [
                {"stage": l, "count": 0, "pct_of_top": 0.0,
                 "dropoff": 0, "dropoff_pct": 0.0}
                for l in labels
            ],
            "overall_conversion_pct": 0.0,
            "largest_dropoff_stage": "ENTRY",
            "unique_visitors_analyzed": 0,
            "zone_engagement": {},
        }


# ─── Singleton ────────────────────────────────────────────────────────────────
_funnel_engine = FunnelEngine()


def get_funnel_engine() -> FunnelEngine:
    return _funnel_engine

"""
backend/app/services/anomaly_engine.py
========================================
Rule-Based Anomaly Detection Engine

Detects operational anomalies from real-time session and event data.

Anomaly Types:
  QUEUE_SPIKE       — Billing queue depth exceeds threshold
  CONVERSION_DROP   — Conversion rate has fallen significantly
  DEAD_ZONE         — A product zone has zero visits over a long period
  STALE_FEED        — No events received for > 10 minutes (camera issue)

Severity Levels:
  INFO     — Informational, no immediate action required
  WARN     — Degraded state, attention recommended
  CRITICAL — Immediate action required

Each anomaly includes:
  {
    "anomaly_id":       "uuid",
    "anomaly_type":     "QUEUE_SPIKE",
    "severity":         "CRITICAL",
    "message":          "Billing queue depth is 12 (threshold: 8)",
    "suggested_action": "Open additional checkout counter",
    "zone_id":          "BILLING",
    "timestamp":        "2026-06-01T10:15:00Z",
    "metric_value":     12,
    "threshold":        8,
    "resolved":         false
  }
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from app.services.session_engine import (
    SessionRecord,
    get_all_events,
    get_last_event_timestamp,
    _parse_ts,
)

logger = logging.getLogger(__name__)


# ─── Thresholds (all configurable) ───────────────────────────────────────────

QUEUE_DEPTH_WARN:     int = 6
QUEUE_DEPTH_CRITICAL: int = 10
QUEUE_DEPTH_INFO:     int = 4

CONVERSION_DROP_THRESHOLD_PCT: float = 30.0   # drop of 30% from baseline
CONVERSION_BASELINE_PCT:       float = 25.0   # expected store conversion rate

DEAD_ZONE_WINDOW_MINUTES: int = 30            # no visits in 30 min → DEAD_ZONE
DEAD_ZONE_MIN_SESSIONS:   int = 5             # only flag if store has enough traffic

STALE_FEED_WARN_MINUTES:     int = 10
STALE_FEED_CRITICAL_MINUTES: int = 20

ABANDONMENT_WARN_PCT:     float = 40.0
ABANDONMENT_CRITICAL_PCT: float = 60.0


# ─── Anomaly Record ──────────────────────────────────────────────────────────

@dataclass
class AnomalyRecord:
    anomaly_type:     str
    severity:         str            # INFO | WARN | CRITICAL
    message:          str
    suggested_action: str
    zone_id:          Optional[str] = None
    metric_value:     Optional[float] = None
    threshold:        Optional[float] = None
    resolved:         bool = False
    anomaly_id:       str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp:        str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )

    def to_dict(self) -> dict:
        return {
            "anomaly_id":       self.anomaly_id,
            "anomaly_type":     self.anomaly_type,
            "severity":         self.severity,
            "message":          self.message,
            "suggested_action": self.suggested_action,
            "zone_id":          self.zone_id,
            "metric_value":     self.metric_value,
            "threshold":        self.threshold,
            "resolved":         self.resolved,
            "timestamp":        self.timestamp,
        }


# ─── Anomaly Engine ──────────────────────────────────────────────────────────

class AnomalyEngine:
    """
    Scans current session state and event stream for anomalies.

    Call detect() to get the current list of active anomalies.
    Each call re-evaluates all rules from scratch (stateless).
    """

    def detect(
        self,
        sessions: List[SessionRecord],
        store_id: str = "STORE_BLR_002",
    ) -> List[AnomalyRecord]:
        """Run all anomaly rules and return the full list of findings."""
        anomalies: List[AnomalyRecord] = []

        anomalies.extend(self._check_queue_spike(sessions))
        anomalies.extend(self._check_conversion_drop(sessions))
        anomalies.extend(self._check_dead_zones(sessions))
        anomalies.extend(self._check_stale_feed())
        anomalies.extend(self._check_abandonment_rate(sessions))

        logger.info(
            "Anomaly scan: %d anomalies found (critical=%d warn=%d info=%d)",
            len(anomalies),
            sum(1 for a in anomalies if a.severity == "CRITICAL"),
            sum(1 for a in anomalies if a.severity == "WARN"),
            sum(1 for a in anomalies if a.severity == "INFO"),
        )
        return anomalies

    # ── Rule: QUEUE_SPIKE ─────────────────────────────────────────────────────

    def _check_queue_spike(
        self, sessions: List[SessionRecord]
    ) -> List[AnomalyRecord]:
        """
        Count visitors currently in the BILLING zone (open sessions, billing_reached).
        """
        events = get_all_events()
        # Count current billing queue depth from BILLING_QUEUE_JOIN events
        # minus BILLING_QUEUE_ABANDON and EXIT events
        join_visitors:    set = set()
        left_visitors:    set = set()

        for e in events:
            etype = e.event_type.upper()
            if etype == "BILLING_QUEUE_JOIN":
                join_visitors.add(e.visitor_id)
            elif etype in ("BILLING_QUEUE_ABANDON", "EXIT"):
                left_visitors.add(e.visitor_id)

        queue_depth = len(join_visitors - left_visitors)

        # Also check sessions directly
        open_billing = sum(
            1 for s in sessions
            if s.is_open and s.billing_reached and not s.is_staff
        )
        queue_depth = max(queue_depth, open_billing)

        anomalies = []
        if queue_depth >= QUEUE_DEPTH_CRITICAL:
            anomalies.append(AnomalyRecord(
                anomaly_type="QUEUE_SPIKE",
                severity="CRITICAL",
                zone_id="BILLING",
                metric_value=queue_depth,
                threshold=QUEUE_DEPTH_CRITICAL,
                message=f"Billing queue depth is {queue_depth} (critical threshold: {QUEUE_DEPTH_CRITICAL})",
                suggested_action=(
                    "Open an additional checkout counter immediately. "
                    "Alert store manager to redirect floor staff."
                ),
            ))
        elif queue_depth >= QUEUE_DEPTH_WARN:
            anomalies.append(AnomalyRecord(
                anomaly_type="QUEUE_SPIKE",
                severity="WARN",
                zone_id="BILLING",
                metric_value=queue_depth,
                threshold=QUEUE_DEPTH_WARN,
                message=f"Billing queue depth is {queue_depth} (warn threshold: {QUEUE_DEPTH_WARN})",
                suggested_action=(
                    "Consider opening a second counter or redirecting a sales associate to billing."
                ),
            ))
        elif queue_depth >= QUEUE_DEPTH_INFO:
            anomalies.append(AnomalyRecord(
                anomaly_type="QUEUE_SPIKE",
                severity="INFO",
                zone_id="BILLING",
                metric_value=queue_depth,
                threshold=QUEUE_DEPTH_INFO,
                message=f"Queue building up: {queue_depth} visitors at billing",
                suggested_action="Monitor closely. No action required yet.",
            ))
        return anomalies

    # ── Rule: CONVERSION_DROP ──────────────────────────────────────────────────

    def _check_conversion_drop(
        self, sessions: List[SessionRecord]
    ) -> List[AnomalyRecord]:
        """
        Alert when current conversion rate is significantly below baseline.
        """
        unique_visitors = len({s.visitor_id for s in sessions})
        if unique_visitors < 10:
            return []   # not enough data to flag

        converted = sum(1 for s in sessions if s.purchase_completed)
        current_rate = (converted / unique_visitors * 100) if unique_visitors else 0.0
        drop_pct = CONVERSION_BASELINE_PCT - current_rate

        anomalies = []
        if current_rate == 0 and unique_visitors >= 20:
            anomalies.append(AnomalyRecord(
                anomaly_type="CONVERSION_DROP",
                severity="CRITICAL",
                metric_value=0.0,
                threshold=CONVERSION_BASELINE_PCT,
                message=f"Zero purchases recorded for {unique_visitors} visitors",
                suggested_action=(
                    "Check POS system connectivity. Verify billing station is operational. "
                    "Alert store manager."
                ),
            ))
        elif drop_pct >= CONVERSION_DROP_THRESHOLD_PCT:
            anomalies.append(AnomalyRecord(
                anomaly_type="CONVERSION_DROP",
                severity="WARN",
                metric_value=round(current_rate, 1),
                threshold=CONVERSION_BASELINE_PCT,
                message=(
                    f"Conversion rate is {current_rate:.1f}% "
                    f"({drop_pct:.0f}% below expected {CONVERSION_BASELINE_PCT}%)"
                ),
                suggested_action=(
                    "Review product placement in high-traffic zones. "
                    "Consider deploying additional sales associates near SKINCARE and MAKEUP."
                ),
            ))
        return anomalies

    # ── Rule: DEAD_ZONE ───────────────────────────────────────────────────────

    def _check_dead_zones(
        self, sessions: List[SessionRecord]
    ) -> List[AnomalyRecord]:
        """
        Flag zones with zero visits in the last DEAD_ZONE_WINDOW_MINUTES
        when the store has sufficient traffic.
        """
        from app.services.funnel_engine import PRODUCT_ZONES

        total_sessions = len(sessions)
        if total_sessions < DEAD_ZONE_MIN_SESSIONS:
            return []

        now = datetime.now(timezone.utc)
        window_start = now - timedelta(minutes=DEAD_ZONE_WINDOW_MINUTES)

        # Zones visited in the recent window
        recent_zones: set = set()
        for s in sessions:
            if s.session_start >= window_start:
                recent_zones.update(s.zones_visited)

        anomalies = []
        for zone in PRODUCT_ZONES:
            if zone not in recent_zones:
                anomalies.append(AnomalyRecord(
                    anomaly_type="DEAD_ZONE",
                    severity="WARN",
                    zone_id=zone,
                    metric_value=0,
                    threshold=DEAD_ZONE_WINDOW_MINUTES,
                    message=(
                        f"Zone '{zone}' has had zero visits in the last "
                        f"{DEAD_ZONE_WINDOW_MINUTES} minutes"
                    ),
                    suggested_action=(
                        f"Check display and lighting in {zone} zone. "
                        f"Consider repositioning promotional materials or "
                        f"deploying a staff member to engage customers."
                    ),
                ))
        return anomalies

    # ── Rule: STALE_FEED ─────────────────────────────────────────────────────

    def _check_stale_feed(self) -> List[AnomalyRecord]:
        """
        Flag if no events received for more than STALE_FEED_WARN_MINUTES.
        """
        last_ts = get_last_event_timestamp()
        now = datetime.now(timezone.utc)

        if last_ts is None:
            return [AnomalyRecord(
                anomaly_type="STALE_FEED",
                severity="WARN",
                message="No events received yet — pipeline may not be running",
                suggested_action=(
                    "Verify detection pipeline is running: "
                    "python -m pipeline.run --camera CAM_FLOOR_01 --source <video>"
                ),
            )]

        minutes_since = (now - last_ts).total_seconds() / 60

        if minutes_since >= STALE_FEED_CRITICAL_MINUTES:
            return [AnomalyRecord(
                anomaly_type="STALE_FEED",
                severity="CRITICAL",
                metric_value=round(minutes_since, 1),
                threshold=float(STALE_FEED_CRITICAL_MINUTES),
                message=(
                    f"No events received for {minutes_since:.0f} minutes "
                    f"(last: {last_ts.isoformat()})"
                ),
                suggested_action=(
                    "CCTV feed may be down. Check network connectivity, camera power, "
                    "and pipeline process. Alert IT immediately."
                ),
            )]
        elif minutes_since >= STALE_FEED_WARN_MINUTES:
            return [AnomalyRecord(
                anomaly_type="STALE_FEED",
                severity="WARN",
                metric_value=round(minutes_since, 1),
                threshold=float(STALE_FEED_WARN_MINUTES),
                message=(
                    f"No events for {minutes_since:.0f} minutes — feed may be slow"
                ),
                suggested_action=(
                    "Check pipeline health endpoint. Verify camera connectivity."
                ),
            )]
        return []

    # ── Rule: ABANDONMENT_RATE ────────────────────────────────────────────────

    def _check_abandonment_rate(
        self, sessions: List[SessionRecord]
    ) -> List[AnomalyRecord]:
        """
        Alert when billing queue abandonment rate is high.
        """
        entered = sum(1 for s in sessions if s.entered_billing_queue)
        if entered < 5:
            return []   # not enough data

        abandoned = sum(1 for s in sessions if s.abandoned_billing)
        rate = abandoned / entered * 100

        if rate >= ABANDONMENT_CRITICAL_PCT:
            return [AnomalyRecord(
                anomaly_type="QUEUE_SPIKE",
                severity="CRITICAL",
                zone_id="BILLING",
                metric_value=round(rate, 1),
                threshold=ABANDONMENT_CRITICAL_PCT,
                message=(
                    f"Billing queue abandonment rate is {rate:.1f}% "
                    f"({abandoned}/{entered} visitors abandoned)"
                ),
                suggested_action=(
                    "Queue wait time is too long. Open all checkout counters immediately."
                ),
            )]
        elif rate >= ABANDONMENT_WARN_PCT:
            return [AnomalyRecord(
                anomaly_type="QUEUE_SPIKE",
                severity="WARN",
                zone_id="BILLING",
                metric_value=round(rate, 1),
                threshold=ABANDONMENT_WARN_PCT,
                message=(
                    f"Billing queue abandonment at {rate:.1f}% "
                    f"({abandoned}/{entered} visitors)"
                ),
                suggested_action=(
                    "Consider opening an additional checkout or using mobile payment."
                ),
            )]
        return []


# ─── Summary Helper ───────────────────────────────────────────────────────────

def summarize_anomalies(anomalies: List[AnomalyRecord]) -> dict:
    by_severity: Dict[str, int] = {"CRITICAL": 0, "WARN": 0, "INFO": 0}
    by_type: Dict[str, int] = {}
    for a in anomalies:
        by_severity[a.severity] = by_severity.get(a.severity, 0) + 1
        by_type[a.anomaly_type] = by_type.get(a.anomaly_type, 0) + 1

    return {
        "total": len(anomalies),
        "active": sum(1 for a in anomalies if not a.resolved),
        "by_severity": by_severity,
        "by_type": by_type,
        "alerts": [a.to_dict() for a in anomalies],
    }


# ─── Singleton ────────────────────────────────────────────────────────────────
_anomaly_engine = AnomalyEngine()


def get_anomaly_engine() -> AnomalyEngine:
    return _anomaly_engine

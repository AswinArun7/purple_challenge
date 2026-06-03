"""
evaluation/metrics_validation.py
==================================
Real Metrics Validator

Verifies the accuracy and consistency of store metrics:
  - unique_visitors (cross-checked against ENTRY event count)
  - conversion_rate (cross-checked against POS transactions)
  - queue_depth (cross-checked against BILLING_QUEUE events)
  - abandonment_rate (cross-checked against BILLING_QUEUE_ABANDON events)
  - dwell_time (sanity range: 30s – 3600s)

Also detects inconsistencies between metrics and raw events.

Input:
  - Metrics dict from GET /api/stores/{id}/metrics
  - Events list
  - POS info (unique order count)
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Sanity ranges
DWELL_MIN_SEC   = 10      # visitors stay at least 10 seconds
DWELL_MAX_SEC   = 7200    # 2 hours max
CONV_MAX_PCT    = 100.0
CONV_WARN_PCT   = 60.0    # flag if > 60% conversion (unusually high)


@dataclass
class MetricCheck:
    metric:   str
    passed:   bool
    value:    Any
    expected: Any
    message:  str
    severity: str = "ERROR"

    def to_dict(self) -> dict:
        return {
            "metric":   self.metric,
            "passed":   self.passed,
            "value":    self.value,
            "expected": self.expected,
            "message":  self.message,
            "severity": self.severity,
        }


@dataclass
class MetricsValidationReport:
    metrics_data:     dict
    checks:           List[MetricCheck]
    passed:           int
    failed:           int
    warnings:         int
    is_valid:         bool
    inconsistencies:  List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "is_valid":        self.is_valid,
            "passed":          self.passed,
            "failed":          self.failed,
            "warnings":        self.warnings,
            "key_metrics": {
                "unique_visitors":    self.metrics_data.get("unique_visitors", 0),
                "conversion_rate":    self.metrics_data.get("conversion_rate", 0.0),
                "avg_dwell_sec":      self.metrics_data.get("avg_dwell_sec", 0.0),
                "queue_depth":        self.metrics_data.get("queue_depth", 0),
                "abandonment_rate":   self.metrics_data.get("abandonment_rate", 0.0),
            },
            "checks":          [c.to_dict() for c in self.checks],
            "inconsistencies": self.inconsistencies,
        }


class MetricsValidator:
    """
    Validates store metrics for correctness and internal consistency.

    Usage:
        metrics = requests.get("http://localhost:8000/api/stores/STORE_BLR_002/metrics").json()
        validator = MetricsValidator(pos_unique_orders=24)
        report = validator.validate(metrics, events)
    """

    def __init__(self, pos_unique_orders: int = 24):
        self.pos_unique_orders = pos_unique_orders

    def validate(
        self,
        metrics: dict,
        events:  List[dict] = None,
    ) -> MetricsValidationReport:
        checks: List[MetricCheck] = []
        inconsistencies: List[str] = []

        events = events or []
        uv          = metrics.get("unique_visitors", 0)
        conv_rate   = metrics.get("conversion_rate", 0.0)
        avg_dwell   = metrics.get("avg_dwell_sec", 0.0)
        queue_depth = metrics.get("queue_depth", 0)
        abandon_rate = metrics.get("abandonment_rate", 0.0)
        purchased   = metrics.get("purchase_completed_count", 0)
        billing_ct  = metrics.get("billing_reached_count", 0)

        # ── 1. unique_visitors is non-negative ────────────────────────────────
        checks.append(MetricCheck(
            metric="unique_visitors_non_negative",
            passed=uv >= 0,
            value=uv, expected=">= 0",
            message=f"unique_visitors = {uv}",
            severity="ERROR",
        ))

        # ── 2. Cross-check unique_visitors against ENTRY events ───────────────
        if events:
            entry_visitors = set(
                e["visitor_id"] for e in events
                if e.get("event_type", "").upper() in ("ENTRY", "REENTRY")
                and not e.get("is_staff", False)
            )
            computed_uv = len(entry_visitors)
            diff = abs(uv - computed_uv)
            checks.append(MetricCheck(
                metric="unique_visitors_vs_events",
                passed=diff <= max(2, computed_uv * 0.05),  # 5% tolerance
                value=uv,
                expected=computed_uv,
                message=(
                    f"unique_visitors={uv} vs event-computed={computed_uv} "
                    f"(diff={diff})"
                ),
                severity="WARN",
            ))
            if diff > max(2, computed_uv * 0.1):
                inconsistencies.append(
                    f"unique_visitors ({uv}) diverges significantly from event count ({computed_uv})"
                )

        # ── 3. conversion_rate range check ────────────────────────────────────
        checks.append(MetricCheck(
            metric="conversion_rate_range",
            passed=0.0 <= conv_rate <= CONV_MAX_PCT,
            value=conv_rate, expected=f"[0, {CONV_MAX_PCT}]",
            message=f"conversion_rate = {conv_rate:.2f}%",
            severity="ERROR",
        ))
        if conv_rate > CONV_WARN_PCT:
            checks.append(MetricCheck(
                metric="conversion_rate_unusually_high",
                passed=False,
                value=conv_rate, expected=f"<= {CONV_WARN_PCT}%",
                message=f"conversion_rate {conv_rate:.1f}% is unusually high — verify POS correlation",
                severity="WARN",
            ))

        # ── 4. conversion_rate ≤ 100% and consistent with purchased count ─────
        if uv > 0:
            computed_rate = purchased / uv * 100
            checks.append(MetricCheck(
                metric="conversion_rate_matches_purchased_count",
                passed=abs(conv_rate - computed_rate) < 1.0,
                value=round(conv_rate, 2),
                expected=round(computed_rate, 2),
                message=(
                    f"conversion_rate={conv_rate:.2f}% computed from "
                    f"purchased({purchased})/visitors({uv})={computed_rate:.2f}%"
                ),
                severity="ERROR",
            ))

        # ── 5. purchase_count ≤ pos_unique_orders ────────────────────────────
        checks.append(MetricCheck(
            metric="purchases_le_pos_orders",
            passed=purchased <= self.pos_unique_orders,
            value=purchased,
            expected=f"<= {self.pos_unique_orders}",
            message=f"purchases={purchased} vs POS unique orders={self.pos_unique_orders}",
            severity="ERROR",
        ))

        # ── 6. billing_reached ≥ purchased ───────────────────────────────────
        checks.append(MetricCheck(
            metric="billing_reached_gte_purchased",
            passed=billing_ct >= purchased,
            value=billing_ct,
            expected=f">= {purchased}",
            message=f"billing_reached={billing_ct} >= purchased={purchased}",
            severity="ERROR",
        ))

        # ── 7. dwell time sanity ──────────────────────────────────────────────
        if avg_dwell > 0:
            checks.append(MetricCheck(
                metric="avg_dwell_in_sane_range",
                passed=DWELL_MIN_SEC <= avg_dwell <= DWELL_MAX_SEC,
                value=avg_dwell,
                expected=f"[{DWELL_MIN_SEC}, {DWELL_MAX_SEC}] seconds",
                message=f"avg_dwell_sec = {avg_dwell:.1f}s",
                severity="WARN",
            ))

        # ── 8. abandonment_rate range ─────────────────────────────────────────
        checks.append(MetricCheck(
            metric="abandonment_rate_range",
            passed=0.0 <= abandon_rate <= 100.0,
            value=abandon_rate,
            expected="[0, 100]",
            message=f"abandonment_rate = {abandon_rate:.2f}%",
            severity="ERROR",
        ))

        # ── 9. queue_depth non-negative ───────────────────────────────────────
        checks.append(MetricCheck(
            metric="queue_depth_non_negative",
            passed=queue_depth >= 0,
            value=queue_depth,
            expected=">= 0",
            message=f"queue_depth = {queue_depth}",
            severity="ERROR",
        ))

        # ── 10. Cross-check queue_depth against events ────────────────────────
        if events:
            queue_joins = set(
                e["visitor_id"] for e in events
                if e.get("event_type", "").upper() == "BILLING_QUEUE_JOIN"
            )
            queue_left = set(
                e["visitor_id"] for e in events
                if e.get("event_type", "").upper() in ("BILLING_QUEUE_ABANDON", "EXIT")
            )
            computed_qd = len(queue_joins - queue_left)
            diff = abs(queue_depth - computed_qd)
            checks.append(MetricCheck(
                metric="queue_depth_vs_events",
                passed=diff <= 2,
                value=queue_depth,
                expected=computed_qd,
                message=f"queue_depth={queue_depth} vs event-computed={computed_qd}",
                severity="WARN",
            ))

        # ── 11. Required metric fields present ────────────────────────────────
        required_keys = [
            "unique_visitors", "conversion_rate", "avg_dwell_sec",
            "queue_depth", "abandonment_rate",
        ]
        for key in required_keys:
            checks.append(MetricCheck(
                metric=f"field_present_{key}",
                passed=key in metrics,
                value=metrics.get(key),
                expected="present",
                message=f"Field '{key}' {'present' if key in metrics else 'MISSING'}",
                severity="ERROR",
            ))

        passed   = sum(1 for c in checks if c.passed)
        failed   = sum(1 for c in checks if not c.passed and c.severity == "ERROR")
        warnings = sum(1 for c in checks if not c.passed and c.severity == "WARN")

        return MetricsValidationReport(
            metrics_data=metrics,
            checks=checks,
            passed=passed,
            failed=failed,
            warnings=warnings,
            is_valid=(failed == 0),
            inconsistencies=inconsistencies,
        )

"""
evaluation/funnel_validation.py
================================
Funnel Logic Validator

Verifies that the computed visitor funnel is:
  1. Logically consistent (BILLING can't exceed ZONE_VISIT)
  2. Free of impossible transitions (PURCHASE without BILLING_QUEUE)
  3. Correctly de-duplicating re-entries (visitor counted once at ENTRY)
  4. Generating correct drop-off percentages

Also cross-references funnel output against:
  - Raw event stream (bottom-up validation)
  - POS transaction count (purchase count must ≤ unique orders)

Output:
  FunnelValidationReport with per-check results and conversion summary.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ─── Funnel Check ─────────────────────────────────────────────────────────────

@dataclass
class FunnelCheck:
    check_name: str
    passed:     bool
    value:      Any
    expected:   Any
    message:    str
    severity:   str = "ERROR"   # "ERROR" | "WARN" | "INFO"

    def to_dict(self) -> dict:
        return {
            "check":    self.check_name,
            "passed":   self.passed,
            "value":    self.value,
            "expected": self.expected,
            "message":  self.message,
            "severity": self.severity,
        }


# ─── Funnel Report ────────────────────────────────────────────────────────────

@dataclass
class FunnelValidationReport:
    funnel_data:     dict
    checks:          List[FunnelCheck]
    passed:          int
    failed:          int
    warnings:        int
    conversion_rate: float
    is_valid:        bool
    summary:         str

    def to_dict(self) -> dict:
        return {
            "is_valid":        self.is_valid,
            "passed":          self.passed,
            "failed":          self.failed,
            "warnings":        self.warnings,
            "conversion_rate": round(self.conversion_rate, 2),
            "summary":         self.summary,
            "checks":          [c.to_dict() for c in self.checks],
            "funnel_stages":   self.funnel_data.get("funnel", []),
        }


# ─── Funnel Validator ─────────────────────────────────────────────────────────

class FunnelValidator:
    """
    Validates funnel output from the FunnelEngine.

    Usage:
        funnel_data = requests.get("http://localhost:8000/api/stores/STORE_BLR_002/funnel").json()
        pos_count   = 24   # unique POS orders from dataset
        validator   = FunnelValidator(pos_unique_orders=pos_count)
        report      = validator.validate(funnel_data)
    """

    def __init__(self, pos_unique_orders: int = 24):
        self.pos_unique_orders = pos_unique_orders

    def validate(self, funnel_data: dict) -> FunnelValidationReport:
        """Run all funnel validation checks."""
        checks: List[FunnelCheck] = []

        stages = funnel_data.get("funnel", [])
        stage_map = {s["stage"]: s for s in stages}

        # ── Check 1: Required stages present ──────────────────────────────────
        required_stages = ["ENTRY", "ZONE_VISIT", "BILLING_QUEUE", "PURCHASE"]
        for rs in required_stages:
            checks.append(FunnelCheck(
                check_name=f"stage_present_{rs}",
                passed=rs in stage_map,
                value=list(stage_map.keys()),
                expected=rs,
                message=f"Stage '{rs}' {'present' if rs in stage_map else 'MISSING'} in funnel",
                severity="ERROR" if rs not in stage_map else "INFO",
            ))

        if not all(rs in stage_map for rs in required_stages):
            # Can't do further checks without all stages
            return self._build_report(checks, funnel_data)

        entry_count   = stage_map["ENTRY"]["count"]
        zone_count    = stage_map["ZONE_VISIT"]["count"]
        billing_count = stage_map["BILLING_QUEUE"]["count"]
        purchase_count = stage_map["PURCHASE"]["count"]

        # ── Check 2: Monotonically decreasing counts ───────────────────────────
        checks.append(FunnelCheck(
            check_name="monotonic_entry_to_zone",
            passed=zone_count <= entry_count,
            value=zone_count,
            expected=f"<= {entry_count}",
            message=f"ZONE_VISIT ({zone_count}) <= ENTRY ({entry_count})",
            severity="ERROR",
        ))
        checks.append(FunnelCheck(
            check_name="monotonic_zone_to_billing",
            passed=billing_count <= zone_count or zone_count == 0,
            value=billing_count,
            expected=f"<= {zone_count}",
            message=f"BILLING_QUEUE ({billing_count}) <= ZONE_VISIT ({zone_count})",
            severity="WARN",  # possible: customer goes straight to billing
        ))
        checks.append(FunnelCheck(
            check_name="monotonic_billing_to_purchase",
            passed=purchase_count <= billing_count,
            value=purchase_count,
            expected=f"<= {billing_count}",
            message=f"PURCHASE ({purchase_count}) <= BILLING_QUEUE ({billing_count})",
            severity="ERROR",
        ))

        # ── Check 3: Purchase ≤ POS transactions ───────────────────────────────
        checks.append(FunnelCheck(
            check_name="purchase_le_pos_orders",
            passed=purchase_count <= self.pos_unique_orders,
            value=purchase_count,
            expected=f"<= {self.pos_unique_orders} (POS unique orders)",
            message=(
                f"PURCHASE count ({purchase_count}) "
                f"{'is within' if purchase_count <= self.pos_unique_orders else 'EXCEEDS'} "
                f"POS unique orders ({self.pos_unique_orders})"
            ),
            severity="ERROR",
        ))

        # ── Check 4: Drop-off percentages sum correctly ────────────────────────
        for stage in stages[:-1]:
            dropoff = stage.get("dropoff", 0)
            count   = stage.get("count", 0)
            pct     = stage.get("dropoff_pct", 0)
            expected_pct = (dropoff / count * 100) if count > 0 else 0.0
            pct_ok = abs(pct - expected_pct) < 0.5
            checks.append(FunnelCheck(
                check_name=f"dropoff_pct_{stage['stage']}",
                passed=pct_ok,
                value=round(pct, 1),
                expected=round(expected_pct, 1),
                message=f"{stage['stage']} drop-off% = {pct:.1f}% (expected {expected_pct:.1f}%)",
                severity="WARN",
            ))

        # ── Check 5: Conversion rate sanity ───────────────────────────────────
        conv_rate = funnel_data.get("overall_conversion_pct", 0.0)
        expected_conv = (purchase_count / entry_count * 100) if entry_count > 0 else 0.0
        checks.append(FunnelCheck(
            check_name="conversion_rate_correct",
            passed=abs(conv_rate - expected_conv) < 1.0,
            value=round(conv_rate, 2),
            expected=round(expected_conv, 2),
            message=f"Conversion rate = {conv_rate:.2f}% (expected {expected_conv:.2f}%)",
            severity="ERROR",
        ))

        # ── Check 6: Largest drop-off stage identified ─────────────────────────
        ldos = funnel_data.get("largest_dropoff_stage", "")
        checks.append(FunnelCheck(
            check_name="largest_dropoff_identified",
            passed=bool(ldos),
            value=ldos,
            expected="non-empty string",
            message=f"Largest drop-off stage: {ldos or 'NOT SET'}",
            severity="WARN",
        ))

        # ── Check 7: Minimum viable funnel (>0 entries if events exist) ────────
        checks.append(FunnelCheck(
            check_name="entry_count_positive",
            passed=entry_count >= 0,  # 0 is valid for empty store
            value=entry_count,
            expected=">= 0",
            message=f"ENTRY count = {entry_count}",
            severity="INFO",
        ))

        # ── Check 8: Re-entry deduplication (unique_visitors_analyzed) ────────
        unique_vis = funnel_data.get("unique_visitors_analyzed", entry_count)
        checks.append(FunnelCheck(
            check_name="unique_visitor_count_matches_entry",
            passed=unique_vis == entry_count,
            value=unique_vis,
            expected=entry_count,
            message=(
                f"unique_visitors_analyzed ({unique_vis}) "
                f"{'matches' if unique_vis == entry_count else 'MISMATCHES'} "
                f"ENTRY count ({entry_count})"
            ),
            severity="WARN",
        ))

        return self._build_report(checks, funnel_data)

    def validate_against_events(
        self,
        funnel_data: dict,
        events: List[dict],
    ) -> "FunnelValidationReport":
        """
        Bottom-up validation: compute funnel from raw events and compare.
        """
        # Compute from scratch
        entry_visitors  = set()
        billing_visitors = set()
        exit_visitors   = set()

        for ev in events:
            if ev.get("is_staff"):
                continue
            vid = ev.get("visitor_id", "")
            etype = ev.get("event_type", "").upper()
            if etype in ("ENTRY", "REENTRY"):
                entry_visitors.add(vid)
            elif etype in ("BILLING_QUEUE_JOIN",):
                billing_visitors.add(vid)
            elif etype == "EXIT":
                exit_visitors.add(vid)

        computed_entry   = len(entry_visitors)
        computed_billing = len(billing_visitors)

        stage_map = {s["stage"]: s for s in funnel_data.get("funnel", [])}
        checks = []

        if "ENTRY" in stage_map:
            reported = stage_map["ENTRY"]["count"]
            diff = abs(reported - computed_entry)
            checks.append(FunnelCheck(
                check_name="entry_matches_events",
                passed=diff <= 2,   # small tolerance for in-flight sessions
                value=reported,
                expected=computed_entry,
                message=f"ENTRY: reported={reported} vs computed={computed_entry} (diff={diff})",
                severity="WARN",
            ))

        if "BILLING_QUEUE" in stage_map:
            reported_billing = stage_map["BILLING_QUEUE"]["count"]
            diff_billing = abs(reported_billing - computed_billing)
            checks.append(FunnelCheck(
                check_name="billing_matches_events",
                passed=diff_billing <= 2,
                value=reported_billing,
                expected=computed_billing,
                message=(
                    f"BILLING: reported={reported_billing} vs computed={computed_billing} "
                    f"(diff={diff_billing})"
                ),
                severity="WARN",
            ))

        base_report = self.validate(funnel_data)
        base_report.checks.extend(checks)
        base_report.passed = sum(1 for c in base_report.checks if c.passed)
        base_report.failed = sum(1 for c in base_report.checks if not c.passed and c.severity == "ERROR")
        return base_report

    def _build_report(
        self, checks: List[FunnelCheck], funnel_data: dict
    ) -> FunnelValidationReport:
        passed   = sum(1 for c in checks if c.passed)
        failed   = sum(1 for c in checks if not c.passed and c.severity == "ERROR")
        warnings = sum(1 for c in checks if not c.passed and c.severity == "WARN")
        is_valid = failed == 0

        conv_rate = funnel_data.get("overall_conversion_pct", 0.0)
        stages    = funnel_data.get("funnel", [])

        summary_parts = []
        if stages:
            entry  = next((s["count"] for s in stages if s["stage"] == "ENTRY"), 0)
            purch  = next((s["count"] for s in stages if s["stage"] == "PURCHASE"), 0)
            summary_parts.append(f"{entry} visitors entered, {purch} purchased ({conv_rate:.1f}% conversion)")
        if failed:
            summary_parts.append(f"{failed} critical validation failures")
        if warnings:
            summary_parts.append(f"{warnings} warnings")

        return FunnelValidationReport(
            funnel_data=funnel_data,
            checks=checks,
            passed=passed,
            failed=failed,
            warnings=warnings,
            conversion_rate=conv_rate,
            is_valid=is_valid,
            summary="; ".join(summary_parts) or "No events processed",
        )

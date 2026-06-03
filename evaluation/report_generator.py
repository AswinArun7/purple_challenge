"""
evaluation/report_generator.py
================================
Evaluation Report Generator

Assembles all validation results into a single Markdown report:
  evaluation/evaluation_report.md

Sections:
  1. Dataset Summary
  2. Video Processing Results
  3. Event Quality Report
  4. Funnel Statistics
  5. Conversion Metrics
  6. Anomaly Summary
  7. Performance Metrics
  8. Validation Checklist
  9. Recommendations
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR   = PROJECT_ROOT / "evaluation"


class ReportGenerator:
    """
    Generates evaluation_report.md from validation results.

    Usage:
        gen = ReportGenerator()
        report_path = gen.generate(
            dataset_manifest=manifest.to_dict(),
            run_summary=run.to_dict(),
            event_report=event_report.to_dict(),
            funnel_report=funnel_report.to_dict(),
            metrics_report=metrics_report.to_dict(),
            perf_report=perf_report.to_dict(),
            anomaly_data=anomaly_data,
        )
        print(f"Report written to: {report_path}")
    """

    def __init__(self, output_dir: str = None):
        self.output_dir = Path(output_dir) if output_dir else OUTPUT_DIR

    def generate(
        self,
        dataset_manifest: dict = None,
        run_summary:      dict = None,
        event_report:     dict = None,
        funnel_report:    dict = None,
        metrics_report:   dict = None,
        perf_report:      dict = None,
        anomaly_data:     dict = None,
    ) -> str:
        """Generate the full markdown report and return the file path."""
        now = datetime.now(timezone.utc)
        sections = [
            self._header(now),
            self._section_dataset(dataset_manifest),
            self._section_videos(run_summary),
            self._section_events(event_report),
            self._section_funnel(funnel_report),
            self._section_metrics(metrics_report),
            self._section_anomalies(anomaly_data),
            self._section_performance(perf_report),
            self._section_checklist(
                dataset_manifest, event_report, funnel_report,
                metrics_report, perf_report
            ),
            self._section_recommendations(
                event_report, funnel_report, metrics_report, perf_report
            ),
            self._footer(now),
        ]

        md_content = "\n\n".join(s for s in sections if s)

        output_path = self.output_dir / "evaluation_report.md"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(md_content)

        logger.info("Evaluation report written to %s", output_path)
        return str(output_path)

    # ─── Sections ─────────────────────────────────────────────────────────────

    def _header(self, now: datetime) -> str:
        return f"""# Purplle Store Intelligence — Evaluation Report

> **Generated:** {now.strftime("%Y-%m-%d %H:%M:%S UTC")}
> **Store:** STORE_BLR_002 (Brigade, Bangalore)
> **Challenge:** Purplle Hiring Challenge — Store Intelligence System

---"""

    def _section_dataset(self, manifest: dict = None) -> str:
        if not manifest:
            return "## 1. Dataset Summary\n\n> ⚠️ Dataset manifest not available."

        summary = manifest.get("summary", {})
        pos     = manifest.get("pos", {})
        layout  = manifest.get("layout", {})
        status  = manifest.get("status", "unknown")

        status_icon = "✅" if status == "valid" else "⚠️" if status == "partial" else "❌"

        lines = [
            "## 1. Dataset Summary\n",
            f"| Property | Value |",
            f"|----------|-------|",
            f"| Status | {status_icon} {status.upper()} |",
            f"| Total Cameras | {summary.get('total_cameras', 0)} |",
            f"| Valid Cameras | {summary.get('valid_cameras', 0)} |",
            f"| Total Video Duration | {summary.get('total_duration_min', 0)} min |",
            f"| Total Video Size | {summary.get('total_video_mb', 0)} MB |",
            f"| POS Transactions | {summary.get('pos_transactions', 0)} line items |",
            f"| POS Unique Orders | {summary.get('pos_unique_orders', 0)} |",
            f"| Layout Available | {'✅' if summary.get('layout_available') else '❌'} |",
            "",
        ]

        if pos.get("valid"):
            lines += [
                "### POS Data",
                f"- **Date range:** {', '.join(pos.get('unique_dates', ['N/A']))}",
                f"- **Time range:** {pos.get('time_range', 'N/A')}",
                f"- **Total revenue:** ₹{pos.get('total_revenue_inr', 0):,.2f}",
                "",
                "**Category breakdown:**",
            ]
            for cat, count in pos.get("categories", {}).items():
                lines.append(f"  - {cat}: {count} items")

        if manifest.get("warnings"):
            lines += ["", "### Warnings"]
            for w in manifest["warnings"]:
                lines.append(f"- ⚠️ {w}")

        return "\n".join(lines)

    def _section_videos(self, run_summary: dict = None) -> str:
        if not run_summary:
            return "## 2. Video Processing Results\n\n> ℹ️ No video processing results available (pipeline not run)."

        cameras = run_summary.get("cameras", [])
        summary = run_summary.get("summary", {})

        lines = [
            "## 2. Video Processing Results\n",
            f"| Camera | Resolution | FPS | Frames | Events | Persons | Status |",
            f"|--------|-----------|-----|--------|--------|---------|--------|",
        ]
        for cam in cameras:
            icon = "✅" if cam.get("status") == "ok" else "❌"
            lines.append(
                f"| {cam['camera_id']} | — | {cam.get('fps_processed', 0)} | "
                f"{cam['frame_count']} | {cam['events_emitted']} | "
                f"{cam['persons_detected']} | {icon} {cam['status']} |"
            )

        lines += [
            "",
            f"**Total:** {run_summary.get('total_frames', 0)} frames, "
            f"{run_summary.get('total_events', 0)} events, "
            f"{run_summary.get('total_duration_sec', 0):.1f}s processing time",
        ]

        return "\n".join(lines)

    def _section_events(self, report: dict = None) -> str:
        if not report:
            return "## 3. Event Quality Report\n\n> ℹ️ No event validation results available."

        score = report.get("quality_score", 0)
        grade = report.get("quality_grade", "?")
        grade_emoji = {"A": "🟢", "B": "🟡", "C": "🟠", "D": "🔴", "F": "❌"}.get(grade, "⚪")

        lines = [
            "## 3. Event Quality Report\n",
            f"**Quality Score: {grade_emoji} {score:.1f}/100 (Grade {grade})**\n",
            f"| Metric | Count |",
            f"|--------|-------|",
            f"| Total Events | {report.get('total_events', 0)} |",
            f"| Valid Events | {report.get('valid_events', 0)} |",
            f"| Schema Errors | {report.get('schema_errors', 0)} |",
            f"| Duplicates | {report.get('duplicates', 0)} |",
            f"| Orphan ENTRYs | {report.get('orphan_entries', 0)} |",
            f"| Orphan EXITs | {report.get('orphan_exits', 0)} |",
            f"| Invalid Transitions | {report.get('invalid_transitions', 0)} |",
            f"| Consistency Errors | {report.get('consistency_errors', 0)} |",
        ]

        issues = report.get("sample_issues", [])[:5]
        if issues:
            lines += ["", "**Sample Issues:**"]
            for issue in issues:
                icon = "❌" if issue["severity"] == "ERROR" else "⚠️"
                lines.append(f"- {icon} [{issue['issue_type']}] {issue['message']}")

        return "\n".join(lines)

    def _section_funnel(self, report: dict = None) -> str:
        if not report:
            return "## 4. Funnel Statistics\n\n> ℹ️ No funnel data available."

        stages = report.get("funnel_stages", [])
        conv   = report.get("conversion_rate", 0.0)
        valid  = report.get("is_valid", False)

        lines = [
            "## 4. Conversion Funnel\n",
            f"**Overall Conversion: {conv:.1f}%** | Validation: {'✅ PASS' if valid else '❌ FAIL'}\n",
        ]

        if stages:
            lines += [
                "```",
            ]
            for s in stages:
                bar_len = int(s.get("pct_of_top", 0) / 2)
                bar = "█" * bar_len + "░" * (50 - bar_len)
                lines.append(
                    f"{s['stage']:20s} {s['count']:5d}  {bar} "
                    f"{s['pct_of_top']:.1f}%  (↓ {s['dropoff_pct']:.1f}% drop)"
                )
            lines.append("```")

        checks = report.get("checks", [])
        failed = [c for c in checks if not c.get("passed") and c.get("severity") == "ERROR"]
        if failed:
            lines += ["", "**Failed Checks:**"]
            for c in failed:
                lines.append(f"- ❌ {c['check']}: {c['message']}")

        return "\n".join(lines)

    def _section_metrics(self, report: dict = None) -> str:
        if not report:
            return "## 5. Store Metrics\n\n> ℹ️ No metrics data available."

        km = report.get("key_metrics", {})
        valid = report.get("is_valid", False)

        lines = [
            "## 5. Store Metrics\n",
            f"**Validation: {'✅ PASS' if valid else '❌ FAIL'}** "
            f"({report.get('passed', 0)} passed, {report.get('failed', 0)} failed, "
            f"{report.get('warnings', 0)} warnings)\n",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Unique Visitors | {km.get('unique_visitors', 0)} |",
            f"| Conversion Rate | {km.get('conversion_rate', 0.0):.2f}% |",
            f"| Avg Dwell Time | {km.get('avg_dwell_sec', 0.0):.1f} sec |",
            f"| Queue Depth | {km.get('queue_depth', 0)} |",
            f"| Abandonment Rate | {km.get('abandonment_rate', 0.0):.2f}% |",
        ]

        inconsistencies = report.get("inconsistencies", [])
        if inconsistencies:
            lines += ["", "**Inconsistencies Detected:**"]
            for inc in inconsistencies:
                lines.append(f"- ⚠️ {inc}")

        return "\n".join(lines)

    def _section_anomalies(self, anomaly_data: dict = None) -> str:
        if not anomaly_data:
            return "## 6. Anomaly Summary\n\n> ℹ️ No anomaly data available."

        total    = anomaly_data.get("total", 0)
        sev      = anomaly_data.get("by_severity", {})
        by_type  = anomaly_data.get("by_type", {})
        alerts   = anomaly_data.get("alerts", [])

        lines = [
            "## 6. Anomaly Summary\n",
            f"**Total Anomalies: {total}** | "
            f"🔴 Critical: {sev.get('CRITICAL', 0)} | "
            f"🟡 Warn: {sev.get('WARN', 0)} | "
            f"🔵 Info: {sev.get('INFO', 0)}\n",
        ]

        if by_type:
            lines += [
                "| Type | Count |",
                "|------|-------|",
            ]
            for t, c in sorted(by_type.items(), key=lambda x: x[1], reverse=True):
                lines.append(f"| {t} | {c} |")

        if alerts:
            lines += ["", "**Active Alerts:**"]
            for a in alerts[:5]:
                sev_icon = {"CRITICAL": "🔴", "WARN": "🟡", "INFO": "🔵"}.get(a["severity"], "⚪")
                lines.append(f"- {sev_icon} **[{a['anomaly_type']}]** {a['message']}")
                lines.append(f"  > *{a['suggested_action']}*")

        return "\n".join(lines)

    def _section_performance(self, report: dict = None) -> str:
        if not report:
            return "## 7. Performance Metrics\n\n> ℹ️ No performance data available."

        summary = report.get("summary", {})
        hw      = report.get("hardware", {})
        results = report.get("results", [])

        lines = [
            "## 7. Performance Metrics\n",
            f"**{summary.get('passed', 0)}/{summary.get('total_benchmarks', 0)} benchmarks passed**\n",
            f"Hardware: {hw.get('cpu', 'unknown')} | "
            f"RAM: {hw.get('ram_gb', '?')} GB | "
            f"CUDA: {'✅' if hw.get('cuda') else '❌'}\n",
            f"| Benchmark | Value | Target | Status |",
            f"|-----------|-------|--------|--------|",
        ]

        for r in results:
            icon = "✅" if r["passed"] else "❌"
            lines.append(
                f"| {r['name']} | {r['value']} {r['unit']} | "
                f"{r['target']} {r['unit']} | {icon} |"
            )

        return "\n".join(lines)

    def _section_checklist(self, *args) -> str:
        dataset_manifest, event_report, funnel_report, metrics_report, perf_report = args

        def check(condition, label: str) -> str:
            icon = "✅" if condition else "❌"
            return f"- {icon} {label}"

        ds = dataset_manifest or {}
        ds_summary = ds.get("summary", {})
        ev = event_report or {}
        fn = funnel_report or {}
        mx = metrics_report or {}
        pf = perf_report or {}

        lines = [
            "## 8. Acceptance Checklist\n",
            check(ds_summary.get("valid_cameras", 0) > 0, "Dataset loaded: videos found"),
            check(ds.get("pos", {}).get("valid"), "Dataset loaded: POS CSV valid"),
            check(ds.get("layout", {}).get("valid"), "Dataset loaded: layout image found"),
            check(ev.get("total_events", 0) > 0, "Events generated from video pipeline"),
            check(ev.get("quality_score", 0) >= 60, f"Event quality ≥ 60 (score={ev.get('quality_score', 0):.1f})"),
            check(fn.get("is_valid", False), "Funnel validation passed"),
            check(mx.get("is_valid", False), "Metrics validation passed"),
            check("unique_visitors" in mx.get("key_metrics", {}), "Metrics API returns unique_visitors"),
            check("conversion_rate" in mx.get("key_metrics", {}), "Metrics API returns conversion_rate"),
            check(pf.get("summary", {}).get("passed", 0) >= 3, "Performance: ≥3 benchmarks pass"),
        ]

        return "\n".join(lines)

    def _section_recommendations(self, *args) -> str:
        event_report, funnel_report, metrics_report, perf_report = args
        ev = event_report or {}
        fn = funnel_report or {}
        mx = metrics_report or {}

        recs = []

        if ev.get("quality_score", 100) < 80:
            recs.append("Improve event quality: check pipeline zone configuration and staff filter thresholds.")

        if ev.get("orphan_entries", 0) > 5:
            recs.append("High orphan ENTRY count: verify video coverage includes the exit door.")

        conv = mx.get("key_metrics", {}).get("conversion_rate", 0)
        if conv == 0 and (mx.get("key_metrics", {}).get("unique_visitors", 0) > 0):
            recs.append("Zero conversion rate: confirm POS CSV path is set to dataset/pos/pos_transactions.csv.")

        fn_stages = fn.get("funnel_stages", [])
        if fn_stages:
            entry = next((s["count"] for s in fn_stages if s["stage"] == "ENTRY"), 0)
            billing = next((s["count"] for s in fn_stages if s["stage"] == "BILLING_QUEUE"), 0)
            if entry > 0 and billing == 0:
                recs.append("No visitors reaching billing: check BILLING zone polygon in config/generated_zones.json.")

        perf_results = (perf_report or {}).get("results", [])
        for r in perf_results:
            if not r.get("passed") and r["name"] == "video_decode_fps":
                recs.append(f"Video FPS below target ({r['value']}): enable CUDA or increase frame_skip.")

        if not recs:
            recs.append("System is performing well. All key metrics are within expected ranges.")

        lines = ["## 9. Recommendations\n"]
        for i, rec in enumerate(recs, 1):
            lines.append(f"{i}. {rec}")

        return "\n".join(lines)

    def _footer(self, now: datetime) -> str:
        return (
            "---\n\n"
            f"*Report generated by Purplle Store Intelligence System*  \n"
            f"*{now.strftime('%Y-%m-%d %H:%M:%S UTC')}*"
        )

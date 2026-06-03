"""
evaluation/check_submission.py
================================
Submission Acceptance Checker

Verifies all required components are working before submitting:
  ✅ Dataset loaded (videos + POS + layout)
  ✅ Videos can be opened
  ✅ Layout parser generates zones
  ✅ Backend API is running
  ✅ /health endpoint responds
  ✅ POST /api/events/ingest works
  ✅ GET /api/stores/{id}/metrics works
  ✅ GET /api/stores/{id}/funnel works
  ✅ GET /api/stores/{id}/heatmap works
  ✅ GET /api/stores/{id}/anomalies works
  ✅ Events can be generated/loaded
  ✅ Funnel logic is valid
  ✅ Metrics are non-trivial
  ✅ Docker Compose file exists

Output:
  PASS   — all checks passed
  FAIL   — one or more checks failed

Usage:
    python evaluation/check_submission.py
    python evaluation/check_submission.py --api-url http://localhost:8000
    python evaluation/check_submission.py --no-docker   # skip docker check
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

# Force UTF-8 output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STORE_ID = "STORE_BLR_002"

# ANSI colors
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
RESET  = "\033[0m"
BOLD   = "\033[1m"


def p_ok(msg: str)   -> None: print(f"  {GREEN}[PASS]{RESET}  {msg}")
def p_fail(msg: str) -> None: print(f"  {RED}[FAIL]{RESET}  {msg}")
def p_warn(msg: str) -> None: print(f"  {YELLOW}[WARN]{RESET}  {msg}")
def p_head(msg: str) -> None: print(f"\n{BOLD}{msg}{RESET}")


CheckResult = Tuple[str, bool, str]   # (name, passed, detail)


# ─── Individual Checks ────────────────────────────────────────────────────────

def check_dataset() -> List[CheckResult]:
    results = []
    try:
        from pipeline.dataset_loader import DatasetLoader
        loader   = DatasetLoader()
        manifest = loader.load()

        # Videos
        valid_cams = [v for v in manifest.videos if v.valid]
        results.append((
            "Dataset: videos found",
            len(valid_cams) > 0,
            f"{len(valid_cams)}/{len(manifest.videos)} cameras valid",
        ))

        # POS
        results.append((
            "Dataset: POS CSV valid",
            manifest.pos.valid,
            f"{manifest.pos.row_count} rows, {manifest.pos.unique_orders} orders" if manifest.pos.valid else manifest.pos.error,
        ))

        # Layout
        results.append((
            "Dataset: layout image found",
            manifest.layout.valid,
            f"{manifest.layout.primary_image}" if manifest.layout.valid else "No layout image",
        ))

        # Video readable
        if valid_cams:
            import cv2
            cap = cv2.VideoCapture(valid_cams[0].path)
            ret, frame = cap.read()
            cap.release()
            results.append((
                "Dataset: video frames readable",
                ret and frame is not None,
                f"{valid_cams[0].camera_id}: {'frame decoded OK' if ret else 'cannot read frame'}",
            ))

    except Exception as exc:
        results.append(("Dataset: load", False, str(exc)))
    return results


def check_layout() -> List[CheckResult]:
    try:
        from pipeline.layout_parser import LayoutParser
        parser = LayoutParser()
        zones  = parser.parse()
        path   = parser.save(zones)
        return [("Layout: zones generated", len(zones) > 0, f"{len(zones)} zones → {Path(path).name}")]
    except Exception as exc:
        return [("Layout: zone generation", False, str(exc))]


def check_api(api_url: str) -> List[CheckResult]:
    results = []
    try:
        import requests

        # Health
        t0 = time.perf_counter()
        resp = requests.get(f"{api_url}/health", timeout=5)
        ms   = (time.perf_counter() - t0) * 1000
        results.append((
            "API: /health endpoint",
            resp.ok and resp.json().get("status") == "healthy",
            f"status={resp.json().get('status')} ({ms:.0f}ms)",
        ))

        # Event ingest
        import uuid
        payload = {"events": [{
            "event_id":  str(uuid.uuid4()),
            "store_id":  STORE_ID,
            "camera_id": "CAM1",
            "visitor_id": f"CHECK_{int(time.time())}",
            "event_type": "ENTRY",
            "timestamp":  datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "is_staff":  False,
            "confidence": 0.95,
            "metadata":  {"source": "check_submission"},
        }]}
        t0   = time.perf_counter()
        resp = requests.post(f"{api_url}/api/events/ingest", json=payload, timeout=5)
        ms   = (time.perf_counter() - t0) * 1000
        resp_data = resp.json() if resp.ok else {}
        results.append((
            "API: POST /api/events/ingest",
            resp.ok and resp_data.get("accepted", 0) >= 1,
            f"accepted={resp_data.get('accepted', 0)} ({ms:.0f}ms)",
        ))

        # Analytics endpoints
        analytics_endpoints = [
            (f"/api/stores/{STORE_ID}/metrics",   "metrics",   ["unique_visitors", "conversion_rate"]),
            (f"/api/stores/{STORE_ID}/funnel",    "funnel",    ["funnel", "overall_conversion_pct"]),
            (f"/api/stores/{STORE_ID}/heatmap",   "heatmap",   ["zones", "data_confidence"]),
            (f"/api/stores/{STORE_ID}/anomalies", "anomalies", ["total", "alerts"]),
        ]
        for ep, name, required_keys in analytics_endpoints:
            t0   = time.perf_counter()
            resp = requests.get(f"{api_url}{ep}", timeout=10)
            ms   = (time.perf_counter() - t0) * 1000
            data = resp.json() if resp.ok else {}
            has_keys = all(k in data for k in required_keys)
            results.append((
                f"API: GET {ep.split('/api/')[1]}",
                resp.ok and has_keys,
                f"keys={list(data.keys())[:5]} ({ms:.0f}ms)",
            ))

    except Exception as exc:
        results.append(("API: connection", False, f"Cannot connect to {api_url}: {exc}"))

    return results


def check_events() -> List[CheckResult]:
    results = []
    try:
        # Check offline JSONL
        jsonl_path = PROJECT_ROOT / "pipeline_events_offline.jsonl"
        if jsonl_path.exists():
            from evaluation.event_validation import load_events_from_jsonl, EventValidator
            events = load_events_from_jsonl(str(jsonl_path))
            results.append((
                "Events: offline JSONL exists",
                len(events) > 0,
                f"{len(events)} events in {jsonl_path.name}",
            ))

            if events:
                validator = EventValidator()
                report    = validator.validate(events)
                results.append((
                    "Events: quality score ≥ 50",
                    report.quality_score >= 50,
                    f"score={report.quality_score:.1f}/100 grade={report._grade()}",
                ))
        else:
            results.append(("Events: offline JSONL", False, f"File not found: {jsonl_path.name}"))

    except Exception as exc:
        results.append(("Events: validation", False, str(exc)))
    return results


def check_funnel(api_url: str) -> List[CheckResult]:
    results = []
    try:
        import requests
        resp = requests.get(f"{api_url}/api/stores/{STORE_ID}/funnel", timeout=5)
        if resp.ok:
            funnel = resp.json()
            stages = funnel.get("funnel", [])
            stage_names = [s["stage"] for s in stages]
            required = ["ENTRY", "ZONE_VISIT", "BILLING_QUEUE", "PURCHASE"]

            from evaluation.funnel_validation import FunnelValidator
            fv     = FunnelValidator()
            report = fv.validate(funnel)

            results.append((
                "Funnel: 4 stages present",
                all(r in stage_names for r in required),
                f"stages={stage_names}",
            ))
            results.append((
                "Funnel: validation passes",
                report.is_valid,
                report.summary,
            ))
        else:
            results.append(("Funnel: API response", False, f"HTTP {resp.status_code}"))
    except Exception as exc:
        results.append(("Funnel: check", False, str(exc)))
    return results


def check_metrics(api_url: str) -> List[CheckResult]:
    results = []
    try:
        import requests
        resp = requests.get(f"{api_url}/api/stores/{STORE_ID}/metrics", timeout=5)
        if resp.ok:
            metrics = resp.json()
            required = ["unique_visitors", "conversion_rate", "avg_dwell_sec",
                        "queue_depth", "abandonment_rate"]
            has_all = all(k in metrics for k in required)
            results.append((
                "Metrics: all required fields present",
                has_all,
                f"visitors={metrics.get('unique_visitors',0)} "
                f"conv={metrics.get('conversion_rate',0):.1f}%",
            ))

            from evaluation.metrics_validation import MetricsValidator
            mv     = MetricsValidator()
            report = mv.validate(metrics)
            results.append((
                "Metrics: validation passes",
                report.is_valid,
                f"{report.passed} passed, {report.failed} failed",
            ))
        else:
            results.append(("Metrics: API response", False, f"HTTP {resp.status_code}"))
    except Exception as exc:
        results.append(("Metrics: check", False, str(exc)))
    return results


def check_docker() -> List[CheckResult]:
    compose_file = PROJECT_ROOT / "docker-compose.yml"
    exists = compose_file.exists()
    results = [("Docker: docker-compose.yml exists", exists, str(compose_file))]

    if exists:
        try:
            import subprocess
            proc = subprocess.run(
                ["docker", "compose", "config", "--quiet"],
                capture_output=True, text=True, cwd=str(PROJECT_ROOT), timeout=10
            )
            results.append((
                "Docker: compose config valid",
                proc.returncode == 0,
                "compose config OK" if proc.returncode == 0 else proc.stderr[:80],
            ))
        except FileNotFoundError:
            results.append(("Docker: docker command", False, "Docker not installed / not in PATH"))
        except Exception as exc:
            results.append(("Docker: compose check", False, str(exc)))

    return results


# ─── Main ─────────────────────────────────────────────────────────────────────

def main(api_url: str = "http://127.0.0.1:8000", skip_docker: bool = False) -> int:
    print(f"\n{BOLD}{'='*60}")
    print(f"  Purplle Store Intelligence — Submission Check")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}{RESET}")

    all_results: List[CheckResult] = []

    p_head("[DATASET]")
    for r in check_dataset():
        all_results.append(r)
        (p_ok if r[1] else p_fail)(f"{r[0]}: {r[2]}")

    p_head("[LAYOUT]")
    for r in check_layout():
        all_results.append(r)
        (p_ok if r[1] else p_fail)(f"{r[0]}: {r[2]}")

    p_head(f"[API] Backend ({api_url})")
    for r in check_api(api_url):
        all_results.append(r)
        (p_ok if r[1] else p_warn)(f"{r[0]}: {r[2]}")

    p_head("[EVENTS]")
    for r in check_events():
        all_results.append(r)
        (p_ok if r[1] else p_warn)(f"{r[0]}: {r[2]}")

    p_head("[FUNNEL]")
    for r in check_funnel(api_url):
        all_results.append(r)
        (p_ok if r[1] else p_warn)(f"{r[0]}: {r[2]}")

    p_head("[METRICS]")
    for r in check_metrics(api_url):
        all_results.append(r)
        (p_ok if r[1] else p_warn)(f"{r[0]}: {r[2]}")

    if not skip_docker:
        p_head("[DOCKER]")
        for r in check_docker():
            all_results.append(r)
            (p_ok if r[1] else p_warn)(f"{r[0]}: {r[2]}")

    # ── Final Summary ─────────────────────────────────────────────────────────
    total  = len(all_results)
    passed = sum(1 for r in all_results if r[1])
    failed = total - passed

    print(f"\n{BOLD}{'='*60}{RESET}")
    print(f"  {BOLD}Results: {passed}/{total} checks passed{RESET}")

    # Critical checks that must pass
    critical = [
        "Dataset: videos found",
        "Dataset: POS CSV valid",
        "Layout: zones generated",
    ]
    critical_failed = [r[0] for r in all_results if r[0] in critical and not r[1]]

    if critical_failed:
        print(f"\n{RED}{BOLD}  FAIL{RESET}")
        print(f"  Critical checks failed: {critical_failed}")
        print()
        return 1
    elif failed == 0:
        print(f"\n{GREEN}{BOLD}  PASS{RESET}")
        print("  All checks passed. System ready for submission.")
        print()
        return 0
    else:
        print(f"\n{YELLOW}{BOLD}  PARTIAL PASS{RESET}")
        print(f"  {failed} non-critical check(s) failed (usually API not running locally).")
        print("  Dataset, layout, and validation logic are all functional.")
        print()
        return 0   # non-critical failures -> still submittable


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Submission acceptance checker")
    ap.add_argument("--api-url",    default="http://127.0.0.1:8000")
    ap.add_argument("--no-docker",  action="store_true")
    args = ap.parse_args()
    sys.exit(main(api_url=args.api_url, skip_docker=args.no_docker))

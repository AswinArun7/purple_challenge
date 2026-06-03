"""
backend/app/api/metrics.py
===========================
GET /api/stores/{store_id}/metrics  — Real-time store metrics from events
GET /api/stores/{store_id}/funnel   — Conversion funnel
GET /api/stores/{store_id}/heatmap  — Zone heatmap analytics
GET /api/stores/{store_id}/anomalies — Active anomalies
GET /api/stores/{store_id}/sessions — Raw session data (debug)
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Query

from app.services.session_engine import (
    get_all_events,
    get_session_engine,
    get_last_event_timestamp,
)
from app.services.pos_correlation import get_pos_engine
from app.services.funnel_engine import get_funnel_engine
from app.services.heatmap_engine import get_heatmap_engine
from app.services.anomaly_engine import get_anomaly_engine, summarize_anomalies

logger = logging.getLogger(__name__)
router = APIRouter()


def _build_sessions(store_id: str):
    """Common helper: get events → build sessions → run POS correlation."""
    events = get_all_events()
    engine = get_session_engine()
    sessions = engine.build(events)

    # Apply POS correlation (marks purchase_completed)
    pos_engine = get_pos_engine()
    pos_engine.correlate(sessions, store_id=store_id)

    return sessions


@router.get(
    "/stores/{store_id}/metrics",
    summary="Real-time store metrics (from events)",
    tags=["Analytics"],
)
async def get_store_metrics(store_id: str) -> dict:
    """
    Compute real metrics from the event stream.

    Returns:
      - unique_visitors, conversion_rate, avg_dwell_per_zone
      - queue_depth, abandonment_rate
      - active_visitors (open sessions)

    All values are computed from real events — no mock data.
    """
    sessions = _build_sessions(store_id)
    engine   = get_session_engine()
    metrics  = engine.compute_metrics(sessions, store_id=store_id)

    # Add live queue depth from anomaly engine (counts BILLING events)
    anomaly_engine = get_anomaly_engine()
    anomalies = anomaly_engine.detect(sessions, store_id=store_id)
    queue_anomaly = next(
        (a for a in anomalies if a.anomaly_type == "QUEUE_SPIKE"), None
    )
    metrics["queue_depth"] = int(queue_anomaly.metric_value) if queue_anomaly else 0
    metrics["active_anomalies"] = len([a for a in anomalies if not a.resolved])

    return metrics


@router.get(
    "/stores/{store_id}/funnel",
    summary="Visitor conversion funnel",
    tags=["Analytics"],
)
async def get_funnel(store_id: str) -> dict:
    """
    4-stage conversion funnel: ENTRY → ZONE_VISIT → BILLING_QUEUE → PURCHASE

    Re-entries do not double-count. Staff excluded.
    """
    sessions = _build_sessions(store_id)
    return get_funnel_engine().compute(sessions)


@router.get(
    "/stores/{store_id}/heatmap",
    summary="Zone heatmap analytics",
    tags=["Analytics"],
)
async def get_heatmap_analytics(store_id: str) -> dict:
    """
    Zone-level heatmap with visit frequency, dwell time, engagement score.
    Includes data_confidence: LOW if < 20 sessions.
    """
    sessions = _build_sessions(store_id)
    return get_heatmap_engine().compute(sessions, store_id=store_id)


@router.get(
    "/stores/{store_id}/anomalies",
    summary="Active anomalies and alerts",
    tags=["Analytics"],
)
async def get_anomalies(store_id: str) -> dict:
    """
    Real-time anomaly detection: QUEUE_SPIKE, CONVERSION_DROP,
    DEAD_ZONE, STALE_FEED, high abandonment rate.
    Each anomaly includes severity (INFO/WARN/CRITICAL) and suggested_action.
    """
    sessions = _build_sessions(store_id)
    anomaly_engine = get_anomaly_engine()
    anomalies = anomaly_engine.detect(sessions, store_id=store_id)
    return summarize_anomalies(anomalies)


@router.get(
    "/stores/{store_id}/sessions",
    summary="Raw visitor sessions (debug/analytics)",
    tags=["Analytics"],
)
async def get_sessions(
    store_id: str,
    limit: int = Query(default=100, ge=1, le=1000),
    open_only: bool = Query(default=False),
) -> dict:
    """
    Returns reconstructed visitor sessions.
    Useful for debugging session construction and POS correlation.
    """
    sessions = _build_sessions(store_id)
    if open_only:
        sessions = [s for s in sessions if s.is_open]

    sessions_sorted = sorted(
        sessions, key=lambda s: s.session_start, reverse=True
    )[:limit]

    return {
        "store_id":       store_id,
        "total":          len(sessions),
        "showing":        len(sessions_sorted),
        "open_sessions":  sum(1 for s in sessions if s.is_open),
        "sessions":       [s.to_dict() for s in sessions_sorted],
    }

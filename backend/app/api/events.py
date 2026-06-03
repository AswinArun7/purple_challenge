"""
backend/app/api/events.py
=========================
POST /api/events/ingest — Receive events from the detection pipeline.

Accepts a batch of StoreEvents in the canonical challenge schema.
Validates with Pydantic, stores to database (or logs if DB unavailable).
Returns per-event success/failure status for idempotency support.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator

import logging

logger = logging.getLogger(__name__)

router = APIRouter()


# ─── Pydantic Schemas ─────────────────────────────────────────────────────────

ALLOWED_EVENT_TYPES = {
    "ENTRY", "EXIT",
    "ZONE_ENTER", "ZONE_EXIT", "ZONE_DWELL",
    "BILLING_QUEUE_JOIN", "BILLING_QUEUE_ABANDON",
    "REENTRY",
}


class IngestEvent(BaseModel):
    """Validates one event from the pipeline (challenge schema)."""
    event_id:   str
    store_id:   str
    camera_id:  str
    visitor_id: str
    event_type: str
    timestamp:  str
    zone_id:    Optional[str]   = None
    dwell_ms:   Optional[int]   = None
    is_staff:   bool            = False
    confidence: float           = Field(ge=0.0, le=1.0, default=1.0)
    metadata:   Dict[str, Any]  = Field(default_factory=dict)

    @field_validator("event_type")
    @classmethod
    def validate_event_type(cls, v: str) -> str:
        if v not in ALLOWED_EVENT_TYPES:
            raise ValueError(f"Unknown event_type: {v}. Allowed: {ALLOWED_EVENT_TYPES}")
        return v

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, v: str) -> str:
        # Accept ISO 8601 with Z or +00:00
        v = v.replace("Z", "+00:00")
        datetime.fromisoformat(v)  # raises ValueError if invalid
        return v


class IngestRequest(BaseModel):
    events: List[IngestEvent] = Field(..., min_length=1, max_length=1000)


class EventResult(BaseModel):
    event_id: str
    status:   str    # "accepted" | "duplicate" | "error"
    message:  Optional[str] = None


class IngestResponse(BaseModel):
    accepted:  int
    duplicates: int
    errors:    int
    results:   List[EventResult]


# ─── In-memory idempotency set (production: use Redis / DB unique index) ──────
_seen_event_ids: set[str] = set()
MAX_SEEN = 50_000


# ─── Route ────────────────────────────────────────────────────────────────────

@router.post(
    "/events/ingest",
    response_model=IngestResponse,
    status_code=status.HTTP_200_OK,
    summary="Ingest events from detection pipeline",
    description="""
Accepts a batch of store events from the CCTV detection pipeline.

Supported event types: ENTRY, EXIT, ZONE_ENTER, ZONE_EXIT,
ZONE_DWELL, BILLING_QUEUE_JOIN, BILLING_QUEUE_ABANDON, REENTRY.

Idempotent: duplicate event_ids are silently acknowledged.
Batch size: 1–1000 events per request.
    """,
    tags=["Events"],
)
async def ingest_events(payload: IngestRequest) -> IngestResponse:
    """
    Validate and store a batch of detection pipeline events.
    """
    results: List[EventResult] = []
    accepted = 0
    duplicates = 0
    errors = 0

    for event in payload.events:
        # ── Idempotency check ──────────────────────────────────────────────
        if event.event_id in _seen_event_ids:
            results.append(EventResult(
                event_id=event.event_id,
                status="duplicate",
                message="Already ingested",
            ))
            duplicates += 1
            continue

        # ── Persist (best-effort; logs if DB unavailable) ──────────────────
        try:
            _store_event(event)
            _seen_event_ids.add(event.event_id)

            # Evict old entries to cap memory
            if len(_seen_event_ids) > MAX_SEEN:
                _seen_event_ids.pop()

            results.append(EventResult(event_id=event.event_id, status="accepted"))
            accepted += 1

            # Feed the in-memory event store for analytics engines
            try:
                from app.services.session_engine import append_event as _append
                _append(event)
            except Exception as ae:
                logger.debug("session_engine.append_event failed: %s", ae)

        except Exception as exc:
            logger.error("Failed to store event %s: %s", event.event_id, exc)
            results.append(EventResult(
                event_id=event.event_id,
                status="error",
                message=str(exc),
            ))
            errors += 1

    logger.info(
        "Ingest batch: total=%d accepted=%d duplicates=%d errors=%d",
        len(payload.events), accepted, duplicates, errors,
    )

    return IngestResponse(
        accepted=accepted,
        duplicates=duplicates,
        errors=errors,
        results=results,
    )


def _store_event(event: IngestEvent) -> None:
    """
    Persist event to database.
    Uses SQLAlchemy if available; falls back to structured logging.

    In production, replace the logging fallback with a proper DB write:
        db_event = StoreEventModel(
            event_id=event.event_id,
            event_type=event.event_type,
            ...
        )
        db.add(db_event)
        db.commit()
    """
    try:
        from app.core.database import SessionLocal
        from app.models.store_event import StoreEvent as StoreEventModel
        from datetime import datetime, timezone

        ts_str = event.timestamp.replace("Z", "+00:00")
        ts = datetime.fromisoformat(ts_str)

        with SessionLocal() as db:
            db_event = StoreEventModel(
                event_id=event.event_id,
                timestamp=ts,
                customer_id=event.visitor_id,
                event_type=event.event_type,
                zone=event.zone_id,
                confidence=event.confidence,
                metadata_={
                    **event.metadata,
                    "is_staff": event.is_staff,
                    "camera_id": event.camera_id,
                    "dwell_ms": event.dwell_ms,
                    "store_id": event.store_id,
                },
            )
            db.add(db_event)
            db.commit()

    except Exception:
        # Fallback: structured log (can be consumed by a log aggregator)
        logger.info(
            "EVENT | id=%s type=%s visitor=%s zone=%s camera=%s store=%s "
            "dwell_ms=%s is_staff=%s confidence=%.3f ts=%s",
            event.event_id,
            event.event_type,
            event.visitor_id,
            event.zone_id,
            event.camera_id,
            event.store_id,
            event.dwell_ms,
            event.is_staff,
            event.confidence,
            event.timestamp,
        )


# ─── GET /events/recent (optional debug endpoint) ─────────────────────────────

@router.get(
    "/events/recent",
    summary="Recent ingested events (debug)",
    tags=["Events"],
)
async def recent_events(limit: int = 50) -> dict:
    """Returns recently seen events (in-memory, for debug only)."""
    from app.services.session_engine import get_all_events
    all_events = get_all_events()
    recent = [ev.dict() if hasattr(ev, "dict") else ev for ev in all_events[-limit:]]
    return {
        "total_seen": len(all_events),
        "events": recent,
        "recent_event_ids": [ev.get("event_id") if isinstance(ev, dict) else getattr(ev, "event_id", "") for ev in recent],
    }

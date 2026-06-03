"""
pipeline/emit.py
================
Event Generation & API Emission

Generates events in the exact Purplle challenge schema:
  {
    "event_id":   "uuid4",
    "store_id":   "STORE_BLR_002",
    "camera_id":  "CAM_ENTRY_01",
    "visitor_id": "VIS_0001",
    "event_type": "ZONE_ENTER",
    "timestamp":  "2026-06-01T10:15:00.123Z",
    "zone_id":    "SKINCARE",
    "dwell_ms":   30000,
    "is_staff":   false,
    "confidence": 0.91,
    "metadata":   {}
  }

Features:
  - In-memory event buffer with configurable batch size
  - Periodic flush (time-based + size-based)
  - Retry with exponential backoff on API failure
  - Idempotency via event_id deduplication (UUID4)
  - Thread-safe buffer (optional threading.Lock)
  - Offline fallback: write to JSONL file if API unreachable
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set
import threading

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from pipeline.config import (
    STORE_ID,
    API_BASE_URL,
    EVENTS_INGEST_ENDPOINT,
    EVENT_BATCH_SIZE,
    EVENT_FLUSH_INTERVAL_SEC,
    API_RETRY_ATTEMPTS,
    API_RETRY_BACKOFF_SEC,
)

logger = logging.getLogger(__name__)


# ─── Event Types (Challenge Schema) ──────────────────────────────────────────

class EventType:
    ENTRY                = "ENTRY"
    EXIT                 = "EXIT"
    ZONE_ENTER           = "ZONE_ENTER"
    ZONE_EXIT            = "ZONE_EXIT"
    ZONE_DWELL           = "ZONE_DWELL"
    BILLING_QUEUE_JOIN   = "BILLING_QUEUE_JOIN"
    BILLING_QUEUE_ABANDON = "BILLING_QUEUE_ABANDON"
    REENTRY              = "REENTRY"


# ─── Canonical Event Schema ───────────────────────────────────────────────────

@dataclass
class StoreEvent:
    """
    Canonical event matching the Purplle challenge schema exactly.
    All fields are serializable to JSON.
    """
    event_id:   str   = field(default_factory=lambda: str(uuid.uuid4()))
    store_id:   str   = STORE_ID
    camera_id:  str   = ""
    visitor_id: str   = ""
    event_type: str   = ""
    timestamp:  str   = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    zone_id:    Optional[str] = None
    dwell_ms:   Optional[int] = None
    is_staff:   bool  = False
    confidence: float = 1.0
    metadata:   dict  = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        # Remove None values unless they're required
        return {k: v for k, v in d.items() if v is not None or k in ("zone_id", "dwell_ms")}

    @staticmethod
    def make_timestamp(ts: Optional[float] = None) -> str:
        if ts is None:
            ts = time.time()
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def build_event(
    event_type: str,
    visitor_id: str,
    camera_id: str,
    *,
    zone_id: Optional[str] = None,
    dwell_ms: Optional[int] = None,
    is_staff: bool = False,
    confidence: float = 1.0,
    timestamp: Optional[float] = None,
    metadata: Optional[dict] = None,
) -> StoreEvent:
    """
    Factory function for creating challenge-schema events.
    Always assigns a fresh UUID event_id for idempotency.
    """
    return StoreEvent(
        event_id   = str(uuid.uuid4()),
        store_id   = STORE_ID,
        camera_id  = camera_id,
        visitor_id = visitor_id,
        event_type = event_type,
        timestamp  = StoreEvent.make_timestamp(timestamp),
        zone_id    = zone_id,
        dwell_ms   = dwell_ms,
        is_staff   = is_staff,
        confidence = round(confidence, 4),
        metadata   = metadata or {},
    )


# ─── HTTP Session with Retry ──────────────────────────────────────────────────

def _make_session(
    retries: int = API_RETRY_ATTEMPTS,
    backoff: float = API_RETRY_BACKOFF_SEC,
) -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


# ─── Event Emitter ────────────────────────────────────────────────────────────

class EventEmitter:
    """
    Buffers events and POSTs them to /api/events/ingest in batches.

    Thread-safe. Supports:
      - Size-triggered flush (every N events)
      - Time-triggered flush (every T seconds)
      - Offline fallback (JSONL file)
      - Idempotency (UUID event_ids; sent_ids set)
    """

    def __init__(
        self,
        api_base_url: str = API_BASE_URL,
        endpoint: str = EVENTS_INGEST_ENDPOINT,
        batch_size: int = EVENT_BATCH_SIZE,
        flush_interval_sec: float = EVENT_FLUSH_INTERVAL_SEC,
        offline_fallback_path: Optional[str] = None,
    ):
        self.api_url = api_base_url.rstrip("/") + endpoint
        self.batch_size = batch_size
        self.flush_interval = flush_interval_sec
        self.offline_path = offline_fallback_path or "pipeline_events_offline.jsonl"

        self._buffer: List[StoreEvent] = []
        self._sent_ids: Set[str] = set()
        self._lock = threading.Lock()
        self._last_flush_ts: float = time.time()
        self._session = _make_session()

        # Stats
        self._total_emitted = 0
        self._total_failed = 0
        self._total_offline = 0

        logger.info("EventEmitter ready → %s (batch=%d, flush=%.1fs)",
                    self.api_url, batch_size, flush_interval_sec)

    def emit(self, event: StoreEvent) -> None:
        """
        Add one event to the buffer.
        Idempotent: duplicate event_ids are silently dropped.
        Triggers flush if buffer is full or flush interval elapsed.
        """
        with self._lock:
            if event.event_id in self._sent_ids:
                logger.debug("Duplicate event_id skipped: %s", event.event_id)
                return

            self._buffer.append(event)
            self._total_emitted += 1

            should_flush = (
                len(self._buffer) >= self.batch_size
                or (time.time() - self._last_flush_ts) >= self.flush_interval
            )

        if should_flush:
            self.flush()

    def emit_many(self, events: List[StoreEvent]) -> None:
        for event in events:
            self.emit(event)

    def flush(self) -> bool:
        """
        Send all buffered events to the API.
        Falls back to offline JSONL if API is unreachable.
        Returns True if flush succeeded.
        """
        with self._lock:
            if not self._buffer:
                return True
            batch = self._buffer[:]
            self._buffer.clear()
            self._last_flush_ts = time.time()

        payload = [e.to_dict() for e in batch]
        success = self._post_batch(payload)

        if success:
            with self._lock:
                for e in batch:
                    self._sent_ids.add(e.event_id)
                    # Limit sent_ids memory (keep last 10k)
                    if len(self._sent_ids) > 10_000:
                        self._sent_ids.pop()
            logger.info("Flushed %d events → API", len(batch))
            return True
        else:
            self._total_failed += len(batch)
            self._write_offline(batch)
            return False

    def _post_batch(self, payload: List[dict]) -> bool:
        """POST a list of events to /api/events/ingest."""
        try:
            resp = self._session.post(
                self.api_url,
                json={"events": payload},
                timeout=10.0,
            )
            if resp.status_code in (200, 201):
                return True
            logger.warning(
                "API returned %d for batch of %d events: %s",
                resp.status_code, len(payload), resp.text[:200],
            )
            return False
        except requests.exceptions.ConnectionError:
            logger.warning("API unreachable (%s) — writing offline", self.api_url)
            return False
        except Exception as exc:
            logger.error("Unexpected error posting events: %s", exc)
            return False

    def _write_offline(self, events: List[StoreEvent]) -> None:
        """Write events to JSONL file as offline fallback."""
        self._total_offline += len(events)
        try:
            with open(self.offline_path, "a", encoding="utf-8") as f:
                for event in events:
                    f.write(json.dumps(event.to_dict()) + "\n")
            logger.warning(
                "Wrote %d events to offline file: %s", len(events), self.offline_path
            )
        except Exception as exc:
            logger.error("Failed to write offline events: %s", exc)

    def stats(self) -> dict:
        with self._lock:
            return {
                "buffer_size": len(self._buffer),
                "total_emitted": self._total_emitted,
                "total_failed": self._total_failed,
                "total_offline": self._total_offline,
                "api_url": self.api_url,
            }

    def __del__(self):
        """Flush remaining events on shutdown."""
        try:
            self.flush()
        except Exception:
            pass


# ─── Convenience: Event Builders ─────────────────────────────────────────────

def make_entry_event(visitor_id, camera_id, confidence=1.0, timestamp=None, is_staff=False) -> StoreEvent:
    return build_event(EventType.ENTRY, visitor_id, camera_id,
                       zone_id="ENTRANCE", confidence=confidence,
                       timestamp=timestamp, is_staff=is_staff)

def make_exit_event(visitor_id, camera_id, confidence=1.0, timestamp=None, is_staff=False, dwell_ms=None) -> StoreEvent:
    return build_event(EventType.EXIT, visitor_id, camera_id,
                       dwell_ms=dwell_ms, confidence=confidence,
                       timestamp=timestamp, is_staff=is_staff)

def make_zone_enter_event(visitor_id, camera_id, zone_id, confidence=1.0, timestamp=None, is_staff=False) -> StoreEvent:
    return build_event(EventType.ZONE_ENTER, visitor_id, camera_id,
                       zone_id=zone_id, confidence=confidence,
                       timestamp=timestamp, is_staff=is_staff)

def make_zone_exit_event(visitor_id, camera_id, zone_id, dwell_ms=None, confidence=1.0, timestamp=None, is_staff=False) -> StoreEvent:
    return build_event(EventType.ZONE_EXIT, visitor_id, camera_id,
                       zone_id=zone_id, dwell_ms=dwell_ms,
                       confidence=confidence, timestamp=timestamp, is_staff=is_staff)

def make_zone_dwell_event(visitor_id, camera_id, zone_id, dwell_ms, confidence=1.0, timestamp=None, is_staff=False) -> StoreEvent:
    return build_event(EventType.ZONE_DWELL, visitor_id, camera_id,
                       zone_id=zone_id, dwell_ms=dwell_ms,
                       confidence=confidence, timestamp=timestamp, is_staff=is_staff)

def make_reentry_event(visitor_id, camera_id, confidence=1.0, timestamp=None, metadata=None) -> StoreEvent:
    return build_event(EventType.REENTRY, visitor_id, camera_id,
                       zone_id="ENTRANCE", confidence=confidence,
                       timestamp=timestamp, metadata=metadata or {})

def make_billing_join_event(visitor_id, camera_id, queue_depth, timestamp=None, is_staff=False) -> StoreEvent:
    return build_event(EventType.BILLING_QUEUE_JOIN, visitor_id, camera_id,
                       zone_id="BILLING", timestamp=timestamp,
                       is_staff=is_staff, metadata={"queue_depth": queue_depth})

def make_billing_abandon_event(visitor_id, camera_id, dwell_ms, queue_depth, timestamp=None, is_staff=False) -> StoreEvent:
    return build_event(EventType.BILLING_QUEUE_ABANDON, visitor_id, camera_id,
                       zone_id="BILLING", dwell_ms=dwell_ms, timestamp=timestamp,
                       is_staff=is_staff, metadata={"queue_depth": queue_depth})

# Analytics Engine Design

> Purplle Store Intelligence System — Real-Time Analytics Engine

---

## 1. Session Construction

### What is a Session?

A **session** is the complete lifecycle of one visitor in the store, bounded by an ENTRY and EXIT event. One `visitor_id` may have multiple sessions (re-entries).

### Construction Algorithm

```
Input: flat list of IngestEvent (sorted by timestamp per visitor)

For each visitor_id:
  1. Sort events chronologically
  2. On ENTRY/REENTRY → open new SessionRecord (close previous if open)
  3. On ZONE_ENTER    → append to zones_visited
  4. On ZONE_EXIT / ZONE_DWELL → accumulate zone_dwell_ms
  5. On BILLING_QUEUE_JOIN → set entered_billing_queue=True
  6. On BILLING_QUEUE_ABANDON → set abandoned_billing=True
  7. On EXIT          → close session (set session_end)
  8. If no EXIT seen  → session remains open (visitor still in store)
```

### Staff Exclusion

- Events with `is_staff=True` are excluded **at session construction time**
- Staff sessions never appear in `SessionRecord` lists
- All downstream analytics receive only customer sessions

### Re-entry Handling

```
Visitor A enters → Session 0 (index=0, reentry=False)
Visitor A exits  → Session 0 closed
Visitor A enters → Session 1 (index=1, reentry=True)
```

- `unique_visitors` counts unique `visitor_id` values across **all sessions**
- A visitor with 2 sessions counts as **1 unique visitor** (not 2)
- `reentries` metric counts the number of sessions where `reentry=True`
- The funnel uses "best session" deduplication (see §4)

### Edge Cases

| Case | Behavior |
|------|----------|
| No ENTRY (orphan EXIT) | Ignored — no session created |
| No EXIT (open session) | Session kept with `session_end=None`, `is_open=True` |
| Duplicate ENTRY | Previous open session closed implicitly at new ENTRY time |
| Staff with billing events | Excluded from all metrics, including queue depth |
| Empty event stream | All metrics return 0 / empty |

---

## 2. POS Correlation

### Challenge Rule

> A visitor is counted as "converted" if they were present in the BILLING zone within **5 minutes before** a POS transaction timestamp.

### Algorithm

```python
For each POS transaction T at time t:
  window = [t - 5min, t]
  candidates = sessions where billing_reached=True
                AND billing_entry_time ∈ window
  best_match = candidate with billing_entry closest to t
  best_match.purchase_completed = True
  remove best_match from candidate pool
```

**Assignment is exclusive**: one transaction → one session. This prevents the same visitor from being counted as two purchases.

### Fallback (No POS File)

If `data/pos_transactions.csv` is missing, the engine falls back to **billing-reached proxy conversion**:

```
conversion_rate = billing_reached_count / unique_visitors × 100
```

The response includes `pos_file_loaded: false` to indicate proxy mode.

### CSV Format

```csv
transaction_id,store_id,timestamp,amount_inr
TXN_001,STORE_BLR_002,2026-06-01T10:15:00Z,850.00
TXN_002,STORE_BLR_002,2026-06-01T10:22:00Z,1200.00
```

---

## 3. Funnel Logic

### 4-Stage Funnel

| Stage | Definition | Deduplication |
|-------|-----------|--------------|
| **ENTRY** | Any unique `visitor_id` with ≥1 session | One visitor = one entry |
| **ZONE_VISIT** | Visited ≥1 product zone (SKINCARE/MAKEUP/HAIRCARE/FRAGRANCE/PERSONAL_CARE) | Best session per visitor |
| **BILLING_QUEUE** | `billing_reached=True` OR `entered_billing_queue=True` | Best session |
| **PURCHASE** | `purchase_completed=True` (set by POS engine) | Best session |

Product zones exclude ENTRANCE and BILLING — navigating through the entrance does not count as "browsing."

### Best-Session Deduplication

For visitors with multiple sessions (re-entries), the session furthest along the funnel is selected:

```
Score 4: purchase_completed
Score 3: billing_reached or entered_billing_queue
Score 2: visited any product zone
Score 1: entered store only
```

This ensures a visitor who browsed on first visit and purchased on re-entry is counted as **converted**, not dropped.

### Drop-off Calculation

```
dropoff[i] = stage[i].count - stage[i+1].count
dropoff_pct[i] = dropoff[i] / stage[i].count × 100
largest_dropoff = stage with highest dropoff_pct
```

---

## 4. Heatmap Engine

### Metrics Per Zone

| Metric | Computation |
|--------|------------|
| `visit_count` | Sum of sessions with zone in `zones_visited` |
| `avg_dwell_sec` | Sum of `zone_dwell_ms` / samples / 1000 |
| `peak_hour` | Hour with most visits (from `session_start.hour`) |
| `intensity` | `visit_count / max_visit_count` ∈ [0, 1] |
| `engagement_score` | `intensity × 60 + dwell_norm × 40` clamped to [0, 100] |

The engagement score weights both visit frequency and dwell time. A zone with many short visits may score differently from a zone with fewer but longer visits.

### Data Confidence

```python
if len(sessions) < 20:
    data_confidence = "LOW"    # not enough data to be statistically meaningful
else:
    data_confidence = "HIGH"
```

This flag is returned both at the store level and per-zone so the frontend can display a warning.

---

## 5. Anomaly Detection

### Rule Summary

| Rule | Trigger | Severity |
|------|---------|---------|
| `QUEUE_SPIKE` | Queue ≥ 4 | INFO |
| `QUEUE_SPIKE` | Queue ≥ 6 | WARN |
| `QUEUE_SPIKE` | Queue ≥ 10 | CRITICAL |
| `CONVERSION_DROP` | 0 purchases, ≥ 20 visitors | CRITICAL |
| `CONVERSION_DROP` | Rate drops 30+ pct-pts below 25% baseline | WARN |
| `DEAD_ZONE` | No visits to product zone in 30 min (store has ≥ 5 sessions) | WARN |
| `STALE_FEED` | No events ever | WARN |
| `STALE_FEED` | No events for 10+ min | WARN |
| `STALE_FEED` | No events for 20+ min | CRITICAL |
| `BILLING_ABANDON` | Abandonment ≥ 40% | WARN |
| `BILLING_ABANDON` | Abandonment ≥ 60% | CRITICAL |

### Anomaly Schema

Every anomaly record is guaranteed to have:
- `anomaly_id` — UUID4
- `anomaly_type` — one of the above
- `severity` — INFO | WARN | CRITICAL
- `message` — human-readable description with actual metric values
- `suggested_action` — concrete operational recommendation
- `timestamp` — ISO 8601 UTC
- `resolved` — always `false` (resolution tracking is a future feature)

### STALE_FEED Detection

The health endpoint and anomaly engine both use the same `get_last_event_timestamp()` function from the event store. This ensures consistent stale-feed detection across the entire API surface.

```
last_event_ts = get_last_event_timestamp()
minutes_since = (now - last_event_ts).seconds / 60

> 20 min → CRITICAL  (feed definitely down)
> 10 min → WARN      (feed may be degraded)
= None   → WARN      (no events received at all)
```

---

## 6. API Endpoints

All endpoints accept `store_id` as a path parameter for multi-store support.

| Endpoint | Description |
|----------|-------------|
| `GET /api/stores/{id}/metrics` | Real-time KPIs from event stream |
| `GET /api/stores/{id}/funnel` | 4-stage conversion funnel |
| `GET /api/stores/{id}/heatmap` | Zone heatmap with engagement scores |
| `GET /api/stores/{id}/anomalies` | Active anomalies with severity |
| `GET /api/stores/{id}/sessions` | Raw sessions (debug/audit) |
| `GET /health` | System health including stale-feed status |

### Metrics Response Structure

```json
{
  "store_id":                  "STORE_BLR_002",
  "unique_visitors":            87,
  "active_visitors":            12,
  "total_sessions":             91,
  "reentries":                   4,
  "conversion_rate":            23.0,
  "avg_dwell_sec":             342.0,
  "avg_dwell_per_zone":        {"SKINCARE": 180, "MAKEUP": 90},
  "billing_reached_count":      31,
  "purchase_completed_count":   20,
  "abandonment_rate":          18.0,
  "queue_depth":                 3,
  "active_anomalies":            1
}
```

---

## 7. Event Flow Architecture

```
Pipeline             Backend                   Analytics
─────────────        ──────────────────        ──────────────
detect.py ──────→ POST /api/events/ingest
tracker.py           │
reid.py              ├─→ _store_event()          (DB / log)
zones.py             │
emit.py              └─→ append_event()  ──────→ _EVENT_STORE (ring buffer)
                                                       │
                                                       ├─→ SessionEngine.build()
                                                       ├─→ POSCorrelationEngine.correlate()
                                                       ├─→ FunnelEngine.compute()
                                                       ├─→ HeatmapEngine.compute()
                                                       └─→ AnomalyEngine.detect()
```

The `_EVENT_STORE` is a 100k-event rolling in-memory buffer. In production, this would be replaced with a time-series database query for the current business day's events.

---

## 8. Edge Case Handling

| Edge Case | Handling |
|-----------|---------|
| **Empty store** | All metrics return 0 / empty; no division by zero |
| **All staff** | Session engine excludes all → metrics reflect 0 customers |
| **Zero purchases + no POS file** | Proxy conversion via billing_reached; `pos_file_loaded: false` |
| **Re-entry visitor** | Counted once at ENTRY; best session used for funnel stages |
| **Open sessions** | Included in unique_visitor count; excluded from avg_dwell (no duration yet) |
| **Stale feed** | STALE_FEED anomaly raised after 10 min; CRITICAL after 20 min |
| **Dead zone** | Only flagged when store has ≥ 5 sessions (avoids noise at open) |
| **Conversion baseline** | Drop flagged only when visitor count ≥ 10 (statistical threshold) |
| **Data confidence LOW** | Heatmap marks all zones LOW; front-end should show a disclaimer |
| **POS transaction unmatched** | Counted in `unmatched_transactions`; no session marked converted |

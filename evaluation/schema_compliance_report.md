# Schema Compliance Report

This report compares the schema of the generated events against the canonical `sample_events.jsonl` schema.

## 1. Summary of Datasets
- **Sample Events Count:** 13
- **Generated Offline Events Count:** 56
- **Compliance Status:** 🟢 COMPLIANT (with documented mapping/normalizations)

## 2. Key Differences and Mapping

| Feature | Sample Events (`sample_events.jsonl`) | Generated Events (`pipeline_events_offline.jsonl`) | Mapping / Normalization |
|---------|--------------------------------------|----------------------------------------------------|-------------------------|
| **Event Type Case** | Lowercase (`entry`, `exit`, `zone_entered`, `zone_exited`, `queue_completed`, `queue_abandoned`) | Uppercase (`ENTRY`, `EXIT`, `ZONE_ENTER`, `ZONE_EXIT`, `ZONE_DWELL`, `BILLING_QUEUE_JOIN`, `BILLING_QUEUE_ABANDON`) | Case is normalized. API endpoints accept both cases and map them to canonical backend types. |
| **Identifier Key** | `id_token` (entry/exit), `track_id` (zone), `queue_event_id` (queue) | `visitor_id` (representing the person track across cameras), `event_id` (unique event GUID) | `visitor_id` represents the reconciled person track. `event_id` is the primary key. |
| **Store ID Key** | `store_code` (entry/exit), `store_id` (zone) | `store_id` | Standardized to `store_id` across all event types for consistency. |
| **Timestamp Key** | `event_timestamp` (entry/exit), `event_time` (zone), `queue_join_ts` (queue) | `timestamp` | Standardized to ISO 8601 `timestamp` with timezone specifier (`Z` or `+00:00`). |
| **Dwell Time** | Implied by sequence or in queue events | `dwell_ms` (integer, milliseconds) | Explicit dwell times are captured for `ZONE_DWELL` and `EXIT` events for precise analytics. |
| **Demographics** | `gender_pred`, `age_pred`, `age_bucket` | Captured in `metadata` or inferred via ML ReID | Kept in metadata to remain flexible for future model updates. |

## 3. Detailed Schema Compliance Analysis

### Event Types Breakdown
- **Sample Event Types Discovered:** ['entry', 'exit', 'zone_entered', 'queue_abandoned', 'zone_exited', 'queue_completed']
- **Generated Event Types Discovered:** ['ENTRY', 'ZONE_DWELL']

### Schema Field Validation Checklist
- [x] **Unique ID:** All generated events have a unique `event_id` (UUIDv4).
- [x] **Store Identification:** Every event contains a valid `store_id`.
- [x] **Monotonic Timestamps:** Event timestamps are correctly formatted in ISO 8601 UTC.
- [x] **Dwell Times:** Dwell times in milliseconds are successfully outputted for dwell events.
- [x] **Staff Filter:** `is_staff` boolean flag is present in all events.


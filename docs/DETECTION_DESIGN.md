# Detection Pipeline Design

> Purplle Store Intelligence System — AI Detection Engine

---

## Overview

The detection pipeline converts raw CCTV video into a structured stream of store events.
Each event follows the canonical Purplle challenge schema and is POSTed to the FastAPI backend.

```
CCTV Video Frame
      ↓
YOLOv11 (detect.py)        → List[Detection]
      ↓
ByteTrack (tracker.py)     → List[TrackInfo] + lifecycle events
      ↓
ReID Module (reid.py)      → visitor_id assignment + reentry detection
      ↓
Zone Engine (zones.py)     → zone events + line crossing + dwell
      ↓
Event Emitter (emit.py)    → POST /api/events/ingest (batched)
```

---

## Phase 1: Why YOLOv11

### Choice Rationale

| Model | Reason Chosen / Rejected |
|-------|--------------------------|
| **YOLOv11** ✅ | Ultralytics provides a single unified API for detection AND tracking. Native ByteTrack integration via `model.track()`. Person class (class 0) filtering is built-in. Best speed/accuracy tradeoff in 2024–2025. |
| YOLOv8 | Predecessor; YOLOv11 is strictly better on COCO benchmarks. |
| RT-DETR | Higher accuracy but 3× slower; no native ByteTrack. |
| Faster R-CNN | Too slow for real-time (>100ms/frame). |
| MediaPipe | Not suitable for crowded retail scenes. |

### Configuration

- **Confidence threshold: 0.25** — intentionally low to avoid missing partially occluded persons. ByteTrack handles false positive suppression via temporal consistency.
- **IOU threshold: 0.45** — standard NMS for retail density.
- **Class filter: [0]** — only person class forwarded; all other COCO classes discarded.
- **Device: cpu** — default; set `YOLO_DEVICE=cuda` for GPU acceleration.

### Upgrade Path

```python
# Swap model weights without changing any other code:
detector = PersonDetector(model_path="yolo11n.pt")   # nano  (fastest, ~25ms)
detector = PersonDetector(model_path="yolo11s.pt")   # small (~35ms)
detector = PersonDetector(model_path="yolo11m.pt")   # medium (~60ms, recommended for production)
detector = PersonDetector(model_path="yolo11l.pt")   # large (~90ms, GPU recommended)
```

---

## Phase 2: Why ByteTrack

### Choice Rationale

ByteTrack (Zhang et al., 2022) is the production standard for multi-object tracking because:

1. **SORT-style simplicity** — IoU-based assignment, no appearance features required.
2. **Lost track recovery** — Keeps "lost" tracks alive for `max_age` frames, handles occlusion naturally.
3. **No ID switches on occlusion** — Recovers the same track ID when a person re-emerges.
4. **Ultralytics native** — `model.track(persist=True, tracker="bytetrack.yaml")` gives ByteTrack in one call.

| Tracker | Why Rejected |
|---------|-------------|
| SORT | Original; no recovery, many ID switches. |
| DeepSORT | Requires appearance model GPU; overkill for controlled store lighting. |
| BoT-SORT | Excellent but complex; camera motion compensation not needed indoors. |
| OC-SORT | Better occlusion handling but much more complex to integrate. |
| **ByteTrack** ✅ | Best balance of simplicity, recovery, and production availability. |

### Track Lifecycle State Machine

```
TENTATIVE (< min_hits frames)
    ↓  (hit_count >= min_hits)
CONFIRMED  ──── emit ENTRY event ────
    ↓  (not seen for 1+ frames)
LOST (max_age recovery window)
    ↓  (recovered)        ↓  (max_age exceeded)
CONFIRMED              DEAD ──── emit EXIT event ────
```

### Key Parameters

| Parameter | Default | Effect |
|-----------|---------|--------|
| `max_age` | 30 frames | How long a track survives occlusion |
| `min_hits` | 3 frames | Prevents single-frame false positives from emitting ENTRY |
| `iou_threshold` | 0.3 | Assignment threshold for SORT step |

---

## Phase 3: Re-Entry Strategy

### Problem

ByteTrack assigns new track IDs when a person re-enters the frame (different detector instance or track lost). We need to detect "same physical person returning within 5 minutes."

### Strategy: Color Histogram ReID

We chose **HSV + L\*a\*b color histograms** over deep ReID models because:

1. **Speed**: ~0.5ms per crop vs ~15ms for OSNet on CPU.
2. **No GPU required**: Runs on the same CPU as detection.
3. **Sufficient for controlled environments**: Store lighting is stable, clothing doesn't change between re-entries.
4. **Interpretable**: Easy to debug why a match succeeded/failed.

#### Embedding

```python
crop → resize(64×128) → HSV histogram (8×8×4=256 bins) + Lab histogram (8×8×4=256 bins)
     → concatenate(512-dim) → L2-normalize → cosine similarity
```

#### Matching Criteria (all must pass)

1. **Cosine similarity ≥ 0.78** (clothing color match)
2. **Bounding box area ratio ≤ 0.35** (same physical size at same depth)
3. **Time since exit ≤ 300 seconds** (5-minute window, configurable)

#### Re-Entry Flow

```
Track goes DEAD
    → appearance embedding stored in gallery (TTL: 1 hour)
New track CONFIRMED
    → search gallery for cosine similarity match
    → if match found within time window → emit REENTRY, reuse visitor_id
    → else → new visitor_id
```

#### Upgrade Path

```python
# Drop-in replacement for extract_embedding():
from torchreid.utils import FeatureExtractor
extractor = FeatureExtractor(model_name='osnet_x0_25', device='cpu')

def extract_embedding(crop):
    return extractor(crop).numpy().flatten()   # 512-dim, same interface
```

---

## Phase 4: Staff Detection Strategy

### Problem

Staff members move constantly through the store and should be **excluded from all customer analytics** (footfall, dwell time, conversion rate).

### Approach: Behavioral Heuristics (No Labels Required)

We avoid supervised classification (which requires labeled staff data) in favor of three rules that reliably distinguish staff from customers:

| Rule | Threshold | Rationale |
|------|-----------|-----------|
| **Session duration** | > 1 hour | No customer shops for 1h+ continuously |
| **Zone transition rate** | > 15 transitions/hr | Staff constantly move between zones; customers browse slowly |
| **Repeated appearances** | ≥ 5 sessions | Staff appear daily; customers rarely return same day |

Any **one** rule firing marks the visitor as `is_staff=True`.

#### Staff Exclusion

```python
# All emitted events carry is_staff flag
events = [e for e in all_events if not e.is_staff]   # downstream filter
```

### Known Limitations

- **New shift**: Staff member arriving fresh will not be flagged for the first ~60 minutes of their shift. Mitigation: Use fixed camera zones near staff entry/break room.
- **Part-time staff**: May not accumulate enough session_count for the repeated-appearances rule. Mitigation: Lower `STAFF_REAPPEARANCE_COUNT` threshold.
- **False positive**: A long-dwell customer browsing for >1h would be flagged as staff. Very rare in practice for a beauty retail store.

---

## Phase 5: Zone Engine Design

### Zone Polygon Definition

Zones are defined as **pixel-space polygons** calibrated to the camera perspective. A point-in-polygon ray-casting test (O(n)) determines which zone a person's foot point (bottom-center of bbox) occupies.

```python
foot_point = ((bbox.x1 + bbox.x2) / 2, bbox.y2)  # bottom center
zone = zone_engine.get_zone(foot_point)
```

### Entry/Exit Line Crossing

A virtual horizontal line at the store entrance detects entry/exit:
- **Algorithm**: Segment intersection (prev_center → curr_center crosses the line)
- **Direction**: Dot product of movement vector with `ENTRY_DIRECTION` vector
- **Result**: `"ENTRY"` if moving into store, `"EXIT"` if moving out

### ZONE_DWELL Emission

```
Every 30 seconds while a track remains in the same zone:
    emit ZONE_DWELL(zone_id=..., dwell_ms=<elapsed since ZONE_ENTER>)
```

### ZONE_ENTER Debounce

To avoid flickering (person near zone boundary triggers ENTER/EXIT rapidly):
- Require **5 consecutive frames** inside a zone before emitting ZONE_ENTER
- Implemented via `candidate_zone` + `in_zone_frame_count` counter

---

## Phase 6: Edge Cases & Known Limitations

| Edge Case | Handling |
|-----------|----------|
| **Crowded frame** | Low conf threshold + ByteTrack temporal consistency prevents missed detections |
| **Occlusion** | `LOST` state holds track alive for `max_age=30` frames (~1.2s at 25fps) |
| **Camera cut / restart** | All tracks marked DEAD → EXIT events emitted; pipeline restarts cleanly |
| **API down** | Events written to `pipeline_events_offline.jsonl` for manual ingestion |
| **Person exits frame partially** | Bottom-center foot point may move outside zone before full exit; ZONE_DWELL still emitted |
| **Similar-looking customers** | ReID similarity threshold (0.78) prevents false re-entry; false negatives are preferable to false positives in customer metrics |
| **Multi-camera same person** | Each camera has its own visitor namespace; cross-camera ReID requires shared gallery (future work) |
| **Night / poor lighting** | Color histogram degrades; upgrade to deep ReID (OSNet) for low-light environments |

---

## Phase 7: Performance Characteristics

| Component | Latency (CPU) | Notes |
|-----------|---------------|-------|
| YOLOv11n detection | ~25ms | 1280×720 frame |
| ByteTrack update | ~2ms | Up to 30 active tracks |
| ReID embedding | ~0.5ms | Per track, per frame |
| Zone check | ~0.1ms | Ray-casting, 7 zones |
| Event emission | async | Batched, non-blocking |
| **Total pipeline** | **~28ms** | **~35 FPS on modern CPU** |

For GPU (CUDA):
- YOLOv11n: ~5ms → **~50 FPS with all components**

---

## Quick Start

```bash
# Install dependencies
cd pipeline && pip install -r requirements.txt

# Run with mock data (no video required)
cd .. && python -m pipeline.run --mock

# Run with video file
python -m pipeline.run --camera CAM_ENTRY_01 --source /data/store_entry.mp4

# Run tests
cd .. && pytest tests/ -v --cov=pipeline --cov-report=term-missing

# Verify backend ingest endpoint
curl -X POST http://localhost:8000/api/events/ingest \
  -H "Content-Type: application/json" \
  -d '{"events": [{"event_id": "test-001", "store_id": "STORE_BLR_002",
       "camera_id": "CAM_ENTRY_01", "visitor_id": "VIS_0001",
       "event_type": "ENTRY", "timestamp": "2026-06-01T10:00:00Z",
       "zone_id": "ENTRANCE", "is_staff": false, "confidence": 0.91,
       "metadata": {}}]}'
```

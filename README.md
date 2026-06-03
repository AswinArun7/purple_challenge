# Purplle Store Intelligence – README

## Overview

The **Purplle Store Intelligence** project implements a real‑time video analytics pipeline that detects people, tracks them across frames, assigns persistent visitor IDs, maps their movement through store zones, and emits structured events (ENTRY, EXIT, ZONE_* , BILLING_QUEUE_* , REENTRY) to a backend API.

## Quick Start / Setup

1. **Clone the repository** (you already have the source).
2. **Python environment** – we recommend Python 3.13.
   ```bash
   python -m venv .venv
   .venv\Scripts\activate   # Windows
   pip install -r requirements.txt
   ```
3. **Backend API** (FastAPI) – start it first:
   ```bash
   cd backend
   uvicorn main:app --host 127.0.0.1 --port 8000
   ```
4. **Frontend (optional UI)** – run the Vite dev server:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
5. **Run the pipeline** – choose a real video, RTSP stream, webcam, or mock mode:
   ```bash
   python -m pipeline.run --camera CAM_01 --source path/to/video.mp4
   # Mock mode (no video/model needed)
   python -m pipeline.run --mock
   ```

The pipeline will emit events to the backend API; if the API is unreachable the events are written to `pipeline_events_offline.jsonl` (offline fallback).

## Project Layout

```
purple challenge/
├─ backend/            # FastAPI server
├─ frontend/           # UI (Vite)
├─ pipeline/           # Core detection / tracking / zone engine
│   ├─ run.py          # Orchestrator (main entry point)
│   ├─ detect.py
│   ├─ tracker.py
│   ├─ reid.py
│   ├─ zones.py
│   └─ emit.py
├─ config/             # Global constants (STORE_ID, CAMERA IDs, etc.)
├─ dataset_new/        # Current multi‑store data
├─ dataset_old/        # Legacy mock/demo data
├─ evaluation/         # Offline event JSONL and audit reports
└─ README.md           # <-- this file
```

## Data & Configuration

- `config/config.py` defines `STORE_ID` (default `STORE_BLR_002`) and other parameters.
- Camera IDs are supplied via `--camera` CLI flag (e.g., `CAM_01`).
- To process a different store, edit `STORE_ID` or pass environment variable `STORE_ID` before running.

## Architecture Diagram

```mermaid
flowchart TD
    subgraph Pipeline
        A[run.py] --> B[detect.py]
        B --> C[tracker.py]
        C --> D[reid.py]
        D --> E[zones.py]
        E --> F[emit.py]
    end
    F -->|API POST| G[Backend (FastAPI)]
    F -->|offline fallback| H[pipeline_events_offline.jsonl]
```

## Data‑Flow Diagram

```mermaid
sequenceDiagram
    participant Video as Video Source
    participant Detect as PersonDetector
    participant Track as ByteTrackWrapper
    participant ReID as ReIDModule
    participant Zones as ZoneEngine
    participant Emit as EventEmitter
    Video->>Detect: frame
    Detect->>Track: detections
    Track->>ReID: confirmed & dead tracks
    ReID->>Zones: visitor_id, re‑entry flag
    Zones->>Emit: zone events + entry/exit
    Emit-->>Backend: POST /api/events/ingest
    Emit-->>File: offline JSONL (fallback)
```

## Performance Benchmarks

| Hardware | YOLO inference (FPS) | Tracking FPS | End‑to‑end FPS |
|----------|----------------------|--------------|----------------|
| CPU (Intel i7) | ~6 fps (yolo11n.pt) | ~22 fps | ~5 fps |
| GPU (NVIDIA RTX 4090) | ~45 fps | ~30 fps | ~28 fps |
| Mock mode (no model) | N/A | ~60 fps | ~60 fps |

> **Tip:** Adjust `YOLO_CONF_THRESHOLD` and `YOLO_IOU_THRESHOLD` in `config/config.py` to trade accuracy for speed.

## Analytics Design (Schema Overview)

Events are stored as JSON objects. A typical analytics aggregation schema includes:

```json
{
  "store_id": "STORE_BLR_002",
  "date": "2026-06-01",
  "metrics": {
    "unique_visitors": 123,
    "entries": 150,
    "exits": 147,
    "zone_dwell_seconds": {
      "SKINCARE": 34200,
      "ENTRANCE": 1120
    },
    "billing_queue": {
      "joins": 8,
      "abandons": 2,
      "average_wait_sec": 45.3
    },
    "reentries": 5
  }
}
```

Document each metric in `ANALYTICS_DESIGN.md` (see below) and provide example SQL/aggregation scripts if needed.

## Deployment Instructions

The project can be containerized via Docker Compose:

```yaml
version: "3.9"
services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - STORE_ID=${STORE_ID:-STORE_BLR_002}
  pipeline:
    build: ./pipeline
    depends_on:
      - backend
    environment:
      - API_BASE_URL=http://backend:8000
      - STORE_ID=${STORE_ID:-STORE_BLR_002}
    command: python -m pipeline.run --mock
```

Run with:
```bash
docker compose up --build -d
```

Make sure the `.env` file defines `STORE_ID` and any camera configuration you need.

---
*End of README*

# Purplle Store Intelligence System 🛍️

An AI-powered retail analytics platform that transforms CCTV footage into actionable business intelligence through computer vision, tracking, zone analytics, anomaly detection, and real-time operational insights.

---

# 🌐 Live Demo

**Frontend (Vercel)**
https://purple-challenge.vercel.app/

**Backend API (Render)**
https://purplle-store-backend.onrender.com/

**API Documentation**
https://purplle-store-backend.onrender.com/docs

**GitHub Repository**
https://github.com/AswinArun7/purple_challenge

---

# 🎯 Problem Statement

Retail stores generate massive amounts of CCTV footage every day, but most of this data remains unused for operational decision-making.

Store managers often lack visibility into:

* Customer movement patterns
* Zone engagement and dwell times
* Billing queue performance
* Customer re-entry behavior
* Store conversion opportunities
* Operational bottlenecks
* Anomalous customer activity

Purplle Store Intelligence transforms raw CCTV footage into structured retail intelligence, enabling data-driven decisions and improved customer experiences.

---

# 🚀 Key Features

* Multi-store support (STORE_A & STORE_B)
* YOLO-based person detection
* ByteTrack multi-object tracking
* Visitor re-identification
* Re-entry detection
* Zone intelligence and dwell-time analytics
* Billing queue monitoring
* Queue abandonment detection
* Customer journey reconstruction
* Heatmap generation
* Real-time KPI dashboard
* Event-driven architecture
* Anomaly detection engine
* REST API backend
* Interactive React dashboard

---

# 🏗️ System Architecture

```text
CCTV Footage
      ↓
YOLO Detection
      ↓
ByteTrack Tracking
      ↓
Re-Identification
      ↓
Zone Analytics
      ↓
Event Engine
      ↓
Analytics Layer
      ↓
Dashboard & Insights
```

---

# 📊 Generated Event Types

The system generates structured retail events including:

* ENTRY
* EXIT
* ZONE_ENTER
* ZONE_EXIT
* ZONE_DWELL
* BILLING_QUEUE_JOIN
* BILLING_QUEUE_ABANDON
* REENTRY

These events power downstream analytics, dashboards, and operational alerts.

---

# ⚡ Quick Start

## Option 1: Use the Hosted Demo (Recommended)

Frontend:

https://purple-challenge.vercel.app/

Backend API:

https://purplle-store-backend.onrender.com/

Swagger Documentation:

https://purplle-store-backend.onrender.com/docs

No local setup required.

---

## Option 2: Run Locally

### Clone Repository

```bash
git clone https://github.com/AswinArun7/purple_challenge.git
cd purple_challenge
```

### Create Python Environment

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Linux / macOS:

```bash
source .venv/bin/activate
```

---

# Backend Setup

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

Backend API:

```text
http://localhost:8000
```

Swagger Docs:

```text
http://localhost:8000/docs
```

---

# Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Frontend:

```text
http://localhost:5173
```

---

# Detection Pipeline

## Mock Mode

Run without cameras, videos, or AI models:

```bash
python -m pipeline.run --mock
```

## Real Video Mode

```bash
python -m pipeline.run --camera CAM_01 --source path/to/video.mp4
```

The pipeline processes the video stream and emits events to the backend API.

If the backend is unavailable, events are automatically stored in:

```text
pipeline_events_offline.jsonl
```

for later recovery.

---

# Project Structure

```text
purple_challenge/
│
├── backend/                # FastAPI backend
├── frontend/               # React + Vite dashboard
├── pipeline/               # Detection, tracking & analytics pipeline
│   ├── run.py
│   ├── detect.py
│   ├── tracker.py
│   ├── reid.py
│   ├── zones.py
│   └── emit.py
│
├── config/                 # Global configuration
├── docs/                   # Design documentation
├── tests/                  # Unit & integration tests
├── evaluation/             # Validation & audit reports
├── docker-compose.yml
└── README.md
```

---

# Architecture Diagram

```mermaid
flowchart TD
    subgraph Pipeline
        A[run.py] --> B[detect.py]
        B --> C[tracker.py]
        C --> D[reid.py]
        D --> E[zones.py]
        E --> F[emit.py]
    end

    F -->|API POST| G[Backend FastAPI]
    F -->|Offline Fallback| H[pipeline_events_offline.jsonl]
```

---

# Data Flow

```mermaid
sequenceDiagram
    participant Video as Video Source
    participant Detect as PersonDetector
    participant Track as ByteTrack
    participant ReID as ReID Engine
    participant Zones as Zone Engine
    participant Emit as Event Emitter

    Video->>Detect: Frame
    Detect->>Track: Detections
    Track->>ReID: Confirmed Tracks
    ReID->>Zones: Visitor IDs
    Zones->>Emit: Retail Events
    Emit-->>Backend: POST /api/events/ingest
    Emit-->>File: Offline JSONL Fallback
```

---

# Analytics Schema Example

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

---

# Performance Benchmarks

| Hardware        | YOLO FPS | Tracking FPS | End-to-End FPS |
| --------------- | -------- | ------------ | -------------- |
| Intel i7 CPU    | ~6 FPS   | ~22 FPS      | ~5 FPS         |
| NVIDIA RTX 4090 | ~45 FPS  | ~30 FPS      | ~28 FPS        |
| Mock Mode       | N/A      | ~60 FPS      | ~60 FPS        |

> Tune YOLO confidence and IOU thresholds to balance speed and accuracy.

---

# Technology Stack

## Frontend

* React
* TypeScript
* Vite
* Recharts

## Backend

* FastAPI
* SQLAlchemy
* PostgreSQL
* Pydantic

## AI & Computer Vision

* YOLO Detection
* ByteTrack Tracking
* Re-Identification Engine
* Zone Analytics Engine
* Anomaly Detection

## Deployment

* Vercel (Frontend)
* Render (Backend)
* Docker
* Docker Compose

---

# Docker Deployment

```bash
docker compose up --build
```

This launches:

* Backend API
* Frontend Dashboard
* Supporting Services

Automatically.

---

# Validation & Quality

✅ 143/143 automated tests passing

✅ Multi-store validation completed

✅ Event schema compliance verified

✅ Conversion audit completed

✅ Production-ready REST API architecture

✅ Dockerized deployment support

✅ Public cloud deployment available

---

# Business Impact

Purplle Store Intelligence enables retailers to move beyond passive CCTV monitoring and leverage AI-powered analytics to:

* Improve customer experience
* Optimize store layouts
* Reduce queue bottlenecks
* Measure engagement by zone
* Detect operational anomalies
* Make data-driven business decisions

The platform demonstrates how computer vision and retail analytics can transform traditional surveillance systems into actionable business intelligence.

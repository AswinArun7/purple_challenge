# Purplle Store Intelligence System 🛍️

> **AI-powered retail store analytics platform** — built as a hiring challenge submission.
> Processes CCTV footage in real-time to deliver actionable insights for store operations managers.

---

## 🧠 AI Pipeline Architecture

```
CCTV Video Feed
      ↓
YOLOv11 Person Detector  (backend/app/ai/detection/)
      ↓
ByteTrack Multi-Object Tracker  (backend/app/ai/tracking/)
      ↓
Unified Event Engine  (backend/app/ai/event_engine/)
      ↓  [Events: STORE_ENTRY, ZONE_ENTER, QUEUE_ALERT, FOOTFALL_SPIKE, ...]
Zone Intelligence + Anomaly Detector  (backend/app/ai/analytics/ + anomalies/)
      ↓
PostgreSQL Database  (SQLAlchemy ORM)
      ↓
FastAPI REST API  (6 endpoints)
      ↓
React Dashboard  (6 pages, Recharts, dark/light theme)
```

---

## 📊 Features

### Frontend (React + Vite + TypeScript)
| Page | Features |
|------|----------|
| **Dashboard** | 6 KPI cards, footfall trend chart, zone occupancy donut, dwell time bar chart |
| **Live Monitoring** | CCTV feed simulation, YOLOv11/ByteTrack overlays, real-time alerts |
| **Heatmap Analytics** | SVG floor plan heatmap, engagement scores, zone ranking |
| **Customer Journey** | Paginated tracking table, journey path breadcrumbs |
| **Alerts & Anomalies** | Severity-filtered alerts, AI recommendations |
| **AI Insights** | Store Manager summary, zone intelligence, operational recommendations |

### Backend (FastAPI + SQLAlchemy)
| Endpoint | Description |
|----------|-------------|
| `GET /api/dashboard` | KPI metrics, footfall trend, zone stats |
| `GET /api/footfall` | Hourly entry/exit data, weekly trend |
| `GET /api/customers` | Paginated customer list with journey paths |
| `GET /api/alerts` | Active + historical anomaly alerts |
| `GET /api/heatmap` | Zone density map + engagement data |
| `GET /api/insights` | AI Store Manager insights + recommendations |

### Unified Event Schema
```json
{
  "event_id": "evt_a1b2c3d4",
  "timestamp": "2026-06-01T18:15:00",
  "customer_id": "cust_0023",
  "event_type": "ZONE_ENTER",
  "zone": "Skincare",
  "confidence": 0.94,
  "track_id": 23,
  "bbox": {"x1": 120, "y1": 80, "x2": 200, "y2": 340},
  "metadata": {}
}
```

**Event Types:** `STORE_ENTRY` · `STORE_EXIT` · `ZONE_ENTER` · `ZONE_EXIT` · `QUEUE_ALERT` · `DWELL_ALERT` · `FOOTFALL_SPIKE`

---

## 🚀 Quick Start

### Option 1: Local Development (Recommended)

**Backend:**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
API available at: http://localhost:8000  
Swagger docs: http://localhost:8000/docs

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```
Dashboard at: http://localhost:5173

### Option 2: Docker Compose

```bash
docker compose up --build
```
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- PostgreSQL: localhost:5432

---

## 📁 Project Structure

```
purple challenge/
├── frontend/               # React + Vite + TypeScript
│   ├── src/
│   │   ├── components/     # Sidebar, Header, KPICard, AlertBadge
│   │   ├── pages/          # 6 dashboard pages
│   │   ├── services/api.ts # Axios API layer
│   │   ├── context/        # Theme context (dark/light)
│   │   ├── hooks/          # useApi hook with auto-refresh
│   │   └── types/          # TypeScript interfaces
│   ├── Dockerfile          # Multi-stage nginx build
│   └── nginx.conf
│
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   │   ├── detection/      # YOLOv11 detector interface
│   │   │   ├── tracking/       # ByteTrack multi-object tracker
│   │   │   ├── analytics/      # Zone intelligence engine
│   │   │   ├── anomalies/      # Statistical anomaly detector
│   │   │   └── event_engine/   # Unified event schema + processor
│   │   ├── api/            # 6 REST endpoint handlers
│   │   ├── models/         # 5 SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic validation schemas
│   │   ├── services/       # Mock data + business logic
│   │   └── core/           # Config + database setup
│   ├── main.py             # FastAPI app entry point
│   ├── requirements.txt
│   └── Dockerfile
│
├── docs/README.md
└── docker-compose.yml
```

---

## 🔧 Environment Variables

**Backend (`.env`):**
```env
DATABASE_URL=postgresql://purplle:purplle123@db:5432/purplle_store
USE_MOCK_DATA=true
YOLO_MODEL_PATH=models/yolov11n.pt
YOLO_CONFIDENCE_THRESHOLD=0.5
```

**Frontend (`.env`):**
```env
VITE_API_URL=http://localhost:8000
```

---

## 🤖 Upgrading from Mock to Real AI

1. **YOLOv11**: Install `ultralytics`, set `USE_MOCK_DATA=false` and `YOLO_MODEL_PATH=models/yolov11n.pt`
2. **ByteTrack**: Install `bytetracker` package and replace the `_mock_update` path
3. **LLM Insights**: Replace `get_insights_data()` in `mock_data.py` with an OpenAI/Gemini call using the same response schema

---

## 📦 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, Vite, TypeScript |
| UI | Vanilla CSS (custom design system), Lucide Icons |
| Charts | Recharts |
| HTTP | Axios |
| Backend | FastAPI, Uvicorn |
| ORM | SQLAlchemy 2.0 |
| Database | PostgreSQL 16 |
| Validation | Pydantic v2 |
| AI/CV (stub) | YOLOv11, ByteTrack |
| Container | Docker, Docker Compose |
| Web Server | Nginx |

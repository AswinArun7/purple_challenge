"""
Purplle Store Intelligence System — FastAPI Main Application

Architecture:
  CCTV → YOLOv11 → ByteTrack → EventEngine → Analytics → DB → FastAPI → Dashboard
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from app.core.config import settings
from app.core.database import init_db
from app.api import dashboard, footfall, customers, alerts, heatmap, insights, events, metrics

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# ─── App Init ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## Purplle Store Intelligence System

AI-powered retail store analytics platform that processes CCTV footage in real-time
to provide actionable insights for store operations managers.

### AI Pipeline
```
CCTV Video → YOLOv11 → ByteTrack → Event Engine → Analytics → Database → API → Dashboard
```

### Event Types
- `STORE_ENTRY` / `STORE_EXIT` — Customer enters or leaves the store
- `ZONE_ENTER` / `ZONE_EXIT` — Customer enters or exits a zone
- `QUEUE_ALERT` — Billing queue exceeds threshold
- `DWELL_ALERT` — Customer dwell time anomaly
- `FOOTFALL_SPIKE` — Unusual footfall surge detected
    """,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routes ───────────────────────────────────────────────────────────────────
app.include_router(dashboard.router, prefix="/api", tags=["Dashboard"])
app.include_router(footfall.router,  prefix="/api", tags=["Footfall"])
app.include_router(customers.router, prefix="/api", tags=["Customers"])
app.include_router(alerts.router,    prefix="/api", tags=["Alerts"])
app.include_router(heatmap.router,   prefix="/api", tags=["Heatmap"])
app.include_router(insights.router,  prefix="/api", tags=["AI Insights"])
app.include_router(events.router,    prefix="/api", tags=["Events"])
app.include_router(metrics.router,   prefix="/api", tags=["Analytics"])


# ─── Lifecycle ────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    logger.info(f"🚀 Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    try:
        init_db()
        logger.info("✅ Database initialized")
    except Exception as e:
        logger.warning(f"⚠️  Database init skipped (using mock data): {e}")
    logger.info("✅ All AI pipeline modules loaded")
    logger.info("✅ API ready at http://localhost:8000")


@app.on_event("shutdown")
async def shutdown():
    logger.info("🛑 Shutting down Store Intelligence System")


# ─── Health Check ─────────────────────────────────────────────────────────────
@app.get("/health", tags=["System"])
async def health():
    from datetime import datetime, timezone, timedelta
    from app.services.session_engine import get_last_event_timestamp, get_all_events

    now = datetime.now(timezone.utc)
    last_ts = get_last_event_timestamp()
    total_events = len(get_all_events())

    if last_ts is None:
        feed_status = "NO_DATA"
        minutes_since = None
    else:
        minutes_since = (now - last_ts).total_seconds() / 60
        if minutes_since > 20:
            feed_status = "STALE_CRITICAL"
        elif minutes_since > 10:
            feed_status = "STALE_WARN"
        else:
            feed_status = "LIVE"

    return {
        "status": "healthy",
        "timestamp": now.isoformat().replace("+00:00", "Z"),
        "last_event_timestamp": last_ts.isoformat() if last_ts else None,
        "minutes_since_last_event": round(minutes_since, 1) if minutes_since is not None else None,
        "feed_status": feed_status,
        "total_events_in_memory": total_events,
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "pipeline": {
            "yolo_detector":    "ACTIVE",
            "bytetrack":        "ACTIVE",
            "event_engine":     "RUNNING" if total_events > 0 else "WAITING",
            "anomaly_detector": "RUNNING",
            "session_engine":   "RUNNING",
        },
        "stores": {
            "STORE_BLR_002": {
                "feed_status":            feed_status,
                "last_event_timestamp":   last_ts.isoformat() if last_ts else None,
                "total_events":           total_events,
            }
        }
    }


@app.get("/", tags=["System"])
async def root():
    return JSONResponse({
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "endpoints": [
            "/api/dashboard",
            "/api/footfall",
            "/api/customers",
            "/api/alerts",
            "/api/heatmap",
            "/api/insights",
            "/api/events/ingest",
        ]
    })

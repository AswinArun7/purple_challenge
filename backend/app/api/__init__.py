from app.api.dashboard import router as dashboard_router
from app.api.footfall import router as footfall_router
from app.api.customers import router as customers_router
from app.api.alerts import router as alerts_router
from app.api.heatmap import router as heatmap_router
from app.api.insights import router as insights_router

__all__ = [
    "dashboard_router",
    "footfall_router",
    "customers_router",
    "alerts_router",
    "heatmap_router",
    "insights_router",
]

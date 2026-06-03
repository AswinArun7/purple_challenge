from fastapi import APIRouter
from app.services.mock_data import get_dashboard_data

router = APIRouter()


@router.get("/dashboard", summary="Main dashboard KPI data")
async def dashboard():
    """
    Returns all KPI metrics for the main dashboard:
    - Footfall today, active customers, avg dwell time, queue length, alerts
    - Hourly footfall trend (today vs yesterday)
    - Zone occupancy and dwell time breakdown
    """
    return get_dashboard_data()

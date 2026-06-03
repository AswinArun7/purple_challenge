from fastapi import APIRouter
from app.services.mock_data import get_footfall_data

router = APIRouter()


@router.get("/footfall", summary="Hourly footfall analytics")
async def footfall():
    """
    Returns detailed footfall data:
    - Hourly entry/exit counts (today vs yesterday)
    - Peak hour, total, average
    - Weekly trend
    """
    return get_footfall_data()

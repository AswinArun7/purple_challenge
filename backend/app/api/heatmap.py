from fastapi import APIRouter
from app.services.mock_data import get_heatmap_data

router = APIRouter()


@router.get("/heatmap", summary="Zone heatmap and spatial analytics")
async def heatmap():
    """
    Returns spatial analytics data:
    - Zone density map with intensity values
    - Engagement scores per zone
    - Most and least visited zones
    - Zone visit counts and dwell times
    """
    return get_heatmap_data()

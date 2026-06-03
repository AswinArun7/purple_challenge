from fastapi import APIRouter
from app.services.mock_data import get_insights_data

router = APIRouter()


@router.get("/insights", summary="AI Store Manager insights and recommendations")
async def insights():
    """
    Returns AI-generated store insights:
    - Daily performance summary (rule-based, LLM-ready)
    - Zone intelligence with recommendations
    - Operational recommendations with priority and impact
    - Customer journey pattern analysis
    - AI pipeline status (YOLOv11, ByteTrack, EventEngine)
    """
    return get_insights_data()

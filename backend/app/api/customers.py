from fastapi import APIRouter, Query
from app.services.mock_data import get_customers_data

router = APIRouter()


@router.get("/customers", summary="Customer tracking data with journey paths")
async def customers(
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
):
    """
    Returns paginated customer list with:
    - Entry/exit times, dwell time
    - Journey path through store zones
    - Current zone for active customers
    - Status: IN_STORE or EXITED
    """
    return get_customers_data(page=page, page_size=page_size)

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query

from app.services.soil_moisture_service import get_soil_moisture

router = APIRouter(
    prefix="/api/environment",
    tags=["Environmental Monitoring"]
)


@router.get("/soil-moisture")
def soil_moisture_endpoint(
    district: str = Query(..., min_length=2),
    start: date = Query(default_factory=lambda: date.today() - timedelta(days=45)),
    end: date = Query(default_factory=date.today)
):
    if end < start:
        raise HTTPException(
            status_code=400,
            detail="End date must be on or after start date."
        )

    if (end - start).days > 120:
        raise HTTPException(
            status_code=400,
            detail="Maximum date range is 120 days."
        )

    try:
        return get_soil_moisture(
            district,
            start.isoformat(),
            (end + timedelta(days=1)).isoformat()
        )
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"SMAP soil-moisture retrieval failed: {str(error)}"
        )

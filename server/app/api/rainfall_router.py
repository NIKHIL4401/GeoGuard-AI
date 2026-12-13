from fastapi import APIRouter, HTTPException, Query
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from urllib.parse import urlencode
import json

router = APIRouter(
    prefix="/api/environment",
    tags=["Environmental Monitoring"]
)

@router.get("/rainfall")
def get_rainfall(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    start: str = Query(..., description="Start date YYYYMMDD"),
    end: str = Query(..., description="End date YYYYMMDD")
):
    try:
        start_date = datetime.strptime(start, "%Y%m%d").date()
        end_date = datetime.strptime(end, "%Y%m%d").date()
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Dates must use YYYYMMDD format."
        )

    if end_date < start_date:
        raise HTTPException(
            status_code=400,
            detail="End date must not be before start date."
        )

    if (end_date - start_date).days > 365:
        raise HTTPException(
            status_code=400,
            detail="Maximum date range is 366 days."
        )

    params = {
        "parameters": "PRECTOTCORR",
        "community": "AG",
        "longitude": longitude,
        "latitude": latitude,
        "start": start,
        "end": end,
        "format": "JSON",
        "time-standard": "UTC"
    }

    url = (
        "https://power.larc.nasa.gov/api/temporal/daily/point?"
        + urlencode(params)
    )

    request = Request(
        url,
        headers={"User-Agent": "GeoGuard-AI/1.0"}
    )

    try:
        with urlopen(request, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))

        rainfall_data = (
            data.get("properties", {})
                .get("parameter", {})
                .get("PRECTOTCORR", {})
        )

        records = []

        for date_key, value in sorted(rainfall_data.items()):
            numeric_value = float(value)

            records.append({
                "date": datetime.strptime(
                    date_key, "%Y%m%d"
                ).strftime("%Y-%m-%d"),
                "rainfall_mm": (
                    None if numeric_value == -999 else numeric_value
                )
            })

        valid_values = [
            item["rainfall_mm"]
            for item in records
            if item["rainfall_mm"] is not None
        ]

        return {
            "status": "success",
            "source": "NASA POWER",
            "parameter": "PRECTOTCORR",
            "description": "Corrected precipitation",
            "unit": "mm/day",
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start,
            "end_date": end,
            "total_records": len(records),
            "valid_records": len(valid_values),
            "total_rainfall_mm": round(sum(valid_values), 2),
            "rainy_days": sum(v > 0 for v in valid_values),
            "records": records
        }

    except (HTTPError, URLError, TimeoutError) as error:
        raise HTTPException(
            status_code=502,
            detail=f"NASA POWER request failed: {str(error)}"
        )
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise HTTPException(
            status_code=502,
            detail=f"Could not process NASA POWER response: {str(error)}"
        )

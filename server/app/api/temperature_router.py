import json
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(
    prefix="/api/environment",
    tags=["Environmental Monitoring"]
)

NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"


@router.get("/temperature")
def get_temperature(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    start: str = Query(...),
    end: str = Query(...)
):
    try:
        start_date = datetime.strptime(start, "%Y%m%d").date()
        end_date = datetime.strptime(end, "%Y%m%d").date()
    except ValueError:
        raise HTTPException(400, "Dates must use YYYYMMDD format.")

    if end_date < start_date:
        raise HTTPException(400, "End date cannot be earlier than start date.")

    if (end_date - start_date).days > 366:
        raise HTTPException(400, "Maximum date range is 366 days.")

    params = {
        "parameters": "T2M,T2M_MAX,T2M_MIN",
        "community": "AG",
        "longitude": longitude,
        "latitude": latitude,
        "start": start,
        "end": end,
        "format": "JSON",
        "time-standard": "LST"
    }

    request = Request(
        f"{NASA_POWER_URL}?{urlencode(params)}",
        headers={"User-Agent": "GeoGuard-AI/1.0"}
    )

    try:
        with urlopen(request, timeout=45) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise HTTPException(502, f"NASA POWER HTTP error: {exc.code}")
    except (URLError, TimeoutError) as exc:
        raise HTTPException(502, f"NASA POWER connection failed: {exc}")
    except Exception as exc:
        raise HTTPException(502, f"NASA POWER request failed: {exc}")

    try:
        params_data = data["properties"]["parameter"]
        mean_data = params_data.get("T2M", {})
        max_data = params_data.get("T2M_MAX", {})
        min_data = params_data.get("T2M_MIN", {})

        def clean(value):
            if value is None or float(value) <= -900:
                return None
            return round(float(value), 2)

        records = []

        for day in sorted(set(mean_data) | set(max_data) | set(min_data)):
            row = {
                "date": datetime.strptime(day, "%Y%m%d").strftime("%Y-%m-%d"),
                "temperature_mean": clean(mean_data.get(day)),
                "temperature_max": clean(max_data.get(day)),
                "temperature_min": clean(min_data.get(day))
            }

            if any(row[key] is not None for key in (
                "temperature_mean", "temperature_max", "temperature_min"
            )):
                records.append(row)

        if not records:
            raise HTTPException(404, "No valid temperature records found.")

        def average(key):
            values = [r[key] for r in records if r[key] is not None]
            return round(sum(values) / len(values), 2) if values else None

        return {
            "status": "success",
            "source": "NASA POWER Daily Point API",
            "latitude": latitude,
            "longitude": longitude,
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
            "unit": "°C",
            "parameters": {
                "T2M": "Daily mean air temperature at 2 metres",
                "T2M_MAX": "Daily maximum air temperature at 2 metres",
                "T2M_MIN": "Daily minimum air temperature at 2 metres"
            },
            "total_records": len(records),
            "averages": {
                "mean": average("temperature_mean"),
                "maximum": average("temperature_max"),
                "minimum": average("temperature_min")
            },
            "latest_observation": records[-1],
            "records": records
        }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, f"Invalid NASA POWER response: {exc}")

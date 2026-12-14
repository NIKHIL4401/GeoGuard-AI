"""Weather intelligence endpoints for GeoGuard AI.
Uses Open-Meteo forecast + historical reanalysis. No API key required for non-commercial use.
"""
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json
import time

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/weather", tags=["Weather Intelligence"])

DISTRICTS = {
    "Jaipur": (26.9124, 75.7873), "Jodhpur": (26.2389, 73.0243),
    "Jaisalmer": (26.9157, 70.9083), "Barmer": (25.7532, 71.4181),
    "Bikaner": (28.0229, 73.3119), "Kota": (25.2138, 75.8648),
    "Udaipur": (24.5854, 73.7125), "Ajmer": (26.4499, 74.6399),
    "Alwar": (27.5530, 76.6346), "Bharatpur": (27.2152, 77.5030),
    "Sikar": (27.6094, 75.1399), "Pali": (25.7711, 73.3234),
    "Churu": (28.2920, 74.9618), "Jhunjhunu": (28.1289, 75.3995),
    "Nagaur": (27.2020, 73.7330), "Tonk": (26.1667, 75.7885),
    "Bundi": (25.4305, 75.6499), "Bhilwara": (25.3407, 74.6313),
    "Chittorgarh": (24.8887, 74.6269), "Dungarpur": (23.8431, 73.7147),
    "Banswara": (23.5461, 74.4340), "Jalore": (25.3456, 72.6150),
    "Sirohi": (24.8853, 72.8575), "Dausa": (26.8932, 76.3375),
    "Karauli": (26.4983, 77.0270), "Dholpur": (26.7025, 77.8934),
    "Sawai_Madhopur": (26.0173, 76.5026), "Rajsamand": (25.0715, 73.8830),
    "Pratapgarh": (24.0319, 74.7810), "Baran": (25.1011, 76.5132),
    "Jhalawar": (24.5967, 76.1640), "Dudu": (26.7000, 75.3000),
    "Kekri": (25.9700, 75.1500),
}

_cache: dict[str, tuple[float, dict[str, Any]]] = {}
CACHE_SECONDS = 21600


def _get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    query = urlencode(params)
    req = Request(f"{url}?{query}", headers={"User-Agent": "GeoGuardAI/1.0"})
    with urlopen(req, timeout=35) as response:
        return json.loads(response.read().decode("utf-8"))


def _safe_num(values, index):
    try:
        value = values[index]
        return float(value) if value is not None else None
    except (IndexError, TypeError, ValueError):
        return None


def _sum_values(values):
    return round(sum(float(v) for v in values if v is not None), 2)


def _historical_normal(lat: float, lon: float, today: date):
    # Five complete calendar years, matched to the same seasonal 31-day window.
    end = today - timedelta(days=6)
    start = date(end.year - 5, 1, 1)
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": start.isoformat(), "end_date": date(end.year - 1, 12, 31).isoformat(),
        "daily": "precipitation_sum,temperature_2m_mean,soil_moisture_0_to_7cm_mean",
        "timezone": "Asia/Kolkata", "precipitation_unit": "mm",
    }
    data = _get_json("https://archive-api.open-meteo.com/v1/archive", params)
    daily = data.get("daily", {})
    dates = daily.get("time", [])
    rain = daily.get("precipitation_sum", [])
    temps = daily.get("temperature_2m_mean", [])
    soil = daily.get("soil_moisture_0_to_7cm_mean", [])
    # Compare the current calendar window with the equivalent day-of-year window
    # in each completed year. Leap-day handling is intentionally approximate ±15 days.
    target = today.timetuple().tm_yday
    per_year: dict[int, list[float]] = {}
    for i, day_text in enumerate(dates):
        day = date.fromisoformat(day_text)
        if day.year >= today.year:
            continue
        doy = day.timetuple().tm_yday
        delta = abs(doy - target)
        delta = min(delta, 366 - delta)
        if delta <= 15:
            value = _safe_num(rain, i)
            if value is not None:
                per_year.setdefault(day.year, []).append(value)
    yearly_totals = [round(sum(v), 2) for _, v in sorted(per_year.items()) if len(v) >= 20]
    normal = round(sum(yearly_totals) / len(yearly_totals), 2) if yearly_totals else None
    return {
        "years_used": sorted(per_year.keys()),
        "yearly_seasonal_rainfall_mm": yearly_totals,
        "seasonal_31day_rainfall_normal_mm": normal,
        "soil_moisture_reference": "ERA5-Land daily mean, 0–7 cm layer",
    }


def _build_weather(district: str) -> dict[str, Any]:
    lat, lon = DISTRICTS[district]
    today = date.today()
    forecast = _get_json("https://api.open-meteo.com/v1/forecast", {
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
        "daily": "precipitation_sum,temperature_2m_mean,temperature_2m_max,precipitation_probability_max,et0_fao_evapotranspiration",
        "past_days": 30, "forecast_days": 7, "timezone": "Asia/Kolkata",
        "precipitation_unit": "mm", "temperature_unit": "celsius",
    })
    daily = forecast.get("daily", {})
    dates = daily.get("time", [])
    rain = daily.get("precipitation_sum", [])
    temps = daily.get("temperature_2m_mean", [])
    probs = daily.get("precipitation_probability_max", [])
    et0 = daily.get("et0_fao_evapotranspiration", [])

    # The API response marks past and future by date; do not label modelled future values as observations.
    observed_cutoff = today - timedelta(days=1)
    observed_indices = [i for i, d in enumerate(dates) if date.fromisoformat(d) <= observed_cutoff][-30:]
    forecast_indices = [i for i, d in enumerate(dates) if date.fromisoformat(d) >= today][:7]
    observed_rain = _sum_values([_safe_num(rain, i) for i in observed_indices])
    forecast_rain = _sum_values([_safe_num(rain, i) for i in forecast_indices])
    observed_days = [dates[i] for i in observed_indices]
    forecast_days = []
    for i in forecast_indices:
        forecast_days.append({
            "date": dates[i], "precipitation_mm": _safe_num(rain, i),
            "temperature_mean_c": _safe_num(temps, i),
            "precipitation_probability_max_pct": _safe_num(probs, i),
            "et0_mm": _safe_num(et0, i),
        })

    historical = _historical_normal(lat, lon, today)
    normal = historical["seasonal_31day_rainfall_normal_mm"]
    anomaly_pct = round(((observed_rain - normal) / normal) * 100, 1) if normal and normal > 0 else None
    deficit_pct = max(0.0, -anomaly_pct) if anomaly_pct is not None else None

    if deficit_pct is None:
        drought_level = "Insufficient baseline"
    elif deficit_pct >= 60:
        drought_level = "High rainfall deficit"
    elif deficit_pct >= 30:
        drought_level = "Elevated rainfall deficit"
    elif deficit_pct >= 15:
        drought_level = "Watch"
    else:
        drought_level = "No major rainfall deficit signal"

    if forecast_rain >= 100:
        flood_level = "High rainfall watch"
    elif forecast_rain >= 50:
        flood_level = "Elevated rainfall watch"
    elif forecast_rain >= 25:
        flood_level = "Rainfall watch"
    else:
        flood_level = "No strong 7-day rainfall signal"

    current = forecast.get("current", {})
    return {
        "status": "success", "district": district.replace("_", " "),
        "coordinates": {"latitude": lat, "longitude": lon},
        "generated_at": datetime.now().astimezone().isoformat(),
        "current_weather": {
            "temperature_c": current.get("temperature_2m"),
            "relative_humidity_pct": current.get("relative_humidity_2m"),
            "precipitation_mm": current.get("precipitation"),
            "wind_speed_kmh": current.get("wind_speed_10m"),
            "weather_code": current.get("weather_code"),
        },
        "recent_30day": {
            "rainfall_mm": observed_rain,
            "period_start": observed_days[0] if observed_days else None,
            "period_end": observed_days[-1] if observed_days else None,
            "daily": [{"date": dates[i], "rainfall_mm": _safe_num(rain, i), "temperature_mean_c": _safe_num(temps, i)} for i in observed_indices],
        },
        "historical_comparison": historical,
        "rainfall_anomaly_pct": anomaly_pct,
        "rainfall_deficit_pct": round(deficit_pct, 1) if deficit_pct is not None else None,
        "drought_screening": {
            "level": drought_level,
            "explanation": "Compares recent 30-day rainfall with a same-season 31-day average from completed historical years. Rainfall deficit alone does not confirm drought.",
        },
        "next_7day": {"rainfall_total_mm": forecast_rain, "daily": forecast_days},
        "flood_screening": {
            "level": flood_level,
            "explanation": "A rainfall-only watch based on the next 7-day forecast total. It is not a flood prediction; terrain, antecedent wetness, river levels and satellite water extent must also be considered.",
        },
        "data_sources": [
            {"name": "Open-Meteo Forecast API", "type": "weather model forecast/current conditions"},
            {"name": "Open-Meteo Historical Weather API (ERA5/ERA5-Land reanalysis)", "type": "historical modelled weather reference"},
        ],
        "data_note": "Weather values are model/reanalysis products at the district reference coordinate, not a rain-gauge average for the entire district. Historical reanalysis may be updated with a short delay.",
    }


@router.get("/{district}")
def get_district_weather(district: str):

    key = district.strip().replace(" ", "_")

    match = next(
        (name for name in DISTRICTS if name.lower() == key.lower()),
        None
    )

    if not match:
        raise HTTPException(
            status_code=404,
            detail=f"Weather coordinates unavailable for district: {district}"
        )

    cached = _cache.get(match)

    # Return fresh cached data
    if cached and time.time() - cached[0] < CACHE_SECONDS:
        return cached[1]

    try:
        result = _build_weather(match)

        result["cache_status"] = "fresh"

        _cache[match] = (time.time(), result)

        return result

    except Exception as exc:

        # If provider fails, return the last successful response
        if cached:

            stale_result = dict(cached[1])

            stale_result["cache_status"] = "stale_fallback"

            stale_result["weather_warning"] = (
                "Live weather provider is temporarily unavailable. "
                "Showing the last successfully retrieved weather data."
            )

            return stale_result

        # No cached data available
        raise HTTPException(
            status_code=503,
            detail=(
                f"Weather provider unavailable: "
                f"{type(exc).__name__}: {exc}"
            )
        )
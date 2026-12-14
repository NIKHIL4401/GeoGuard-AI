"""GeoGuard AI Weather Intelligence API.

Uses Open-Meteo forecast and historical reanalysis.
Includes separate caching and graceful provider-failure handling.
"""

from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import json
import time

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/weather", tags=["Weather Intelligence"])

DISTRICTS = {
    "Jaipur": (26.9124, 75.7873),
    "Jodhpur": (26.2389, 73.0243),
    "Jaisalmer": (26.9157, 70.9083),
    "Barmer": (25.7532, 71.4181),
    "Bikaner": (28.0229, 73.3119),
    "Kota": (25.2138, 75.8648),
    "Udaipur": (24.5854, 73.7125),
    "Ajmer": (26.4499, 74.6399),
    "Alwar": (27.5530, 76.6346),
    "Bharatpur": (27.2152, 77.5030),
    "Sikar": (27.6094, 75.1399),
    "Pali": (25.7711, 73.3234),
    "Churu": (28.2920, 74.9618),
    "Jhunjhunu": (28.1289, 75.3995),
    "Nagaur": (27.2020, 73.7330),
    "Tonk": (26.1667, 75.7885),
    "Bundi": (25.4305, 75.6499),
    "Bhilwara": (25.3407, 74.6313),
    "Chittorgarh": (24.8887, 74.6269),
    "Dungarpur": (23.8431, 73.7147),
    "Banswara": (23.5461, 74.4340),
    "Jalore": (25.3456, 72.6150),
    "Sirohi": (24.8853, 72.8575),
    "Dausa": (26.8932, 76.3375),
    "Karauli": (26.4983, 77.0270),
    "Dholpur": (26.7025, 77.8934),
    "Sawai_Madhopur": (26.0173, 76.5026),
    "Rajsamand": (25.0715, 73.8830),
    "Pratapgarh": (24.0319, 74.7810),
    "Baran": (25.1011, 76.5132),
    "Jhalawar": (24.5967, 76.1640),
    "Dudu": (26.7000, 75.3000),
    "Kekri": (25.9700, 75.1500),
}

# Separate in-memory caches
_forecast_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_historical_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_result_cache: dict[str, tuple[float, dict[str, Any]]] = {}

FORECAST_CACHE_SECONDS = 21600
HISTORICAL_CACHE_SECONDS = 2592000
RESULT_CACHE_SECONDS = 21600


def _get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    query = urlencode(params)
    request = Request(
        f"{url}?{query}",
        headers={
            "User-Agent": "GeoGuardAI/1.0",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(request, timeout=40) as response:
            return json.loads(response.read().decode("utf-8"))

    except HTTPError as exc:
        if exc.code == 429:
            raise RuntimeError(
                "Open-Meteo rate limit reached (HTTP 429)."
            ) from exc

        raise RuntimeError(
            f"Weather provider returned HTTP {exc.code}"
        ) from exc

    except URLError as exc:
        raise RuntimeError(
            f"Weather provider connection failed: {exc.reason}"
        ) from exc


def _safe_num(values, index):
    try:
        value = values[index]
        return float(value) if value is not None else None
    except (IndexError, TypeError, ValueError):
        return None


def _sum_values(values):
    return round(
        sum(float(v) for v in values if v is not None), 2
    )



MET_NORWAY_CACHE_SECONDS = 10800
_met_norway_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def _get_met_norway_forecast(
    district: str, lat: float, lon: float
) -> dict[str, Any]:
    cached = _met_norway_cache.get(district)

    if cached and time.time() - cached[0] < MET_NORWAY_CACHE_SECONDS:
        return cached[1]

    params = {
        "lat": lat,
        "lon": lon,
    }

    query = urlencode(params)
    request = Request(
        f"https://api.met.no/weatherapi/locationforecast/2.0/compact?{query}",
        headers={
            "User-Agent": (
                "GeoGuardAI/1.0 "
                "(https://github.com/NIKHIL4401/GeoGuard-AI)"
            ),
            "Accept": "application/json",
        },
    )

    with urlopen(request, timeout=40) as response:
        raw = json.loads(response.read().decode("utf-8"))

    properties = raw.get("properties", {})
    timeseries = properties.get("timeseries", [])

    if not timeseries:
        raise RuntimeError("MET Norway returned no forecast timeseries.")

    from zoneinfo import ZoneInfo

    local_tz = ZoneInfo("Asia/Kolkata")
    now = datetime.now().astimezone(local_tz)

    daily_data: dict[str, dict[str, Any]] = {}

    nearest = None
    nearest_difference = None

    for item in timeseries:
        timestamp = datetime.fromisoformat(
            item["time"].replace("Z", "+00:00")
        )
        local_time = timestamp.astimezone(local_tz)

        difference = abs((timestamp - datetime.now().astimezone().astimezone(
            timestamp.tzinfo
        )).total_seconds())

        if nearest_difference is None or difference < nearest_difference:
            nearest = item
            nearest_difference = difference

        if local_time.date() < now.date():
            continue

        data = item.get("data", {})
        instant = data.get("instant", {}).get("details", {})

        period = (
            data.get("next_1_hours", {}).get("details")
            or data.get("next_6_hours", {}).get("details")
            or data.get("next_12_hours", {}).get("details")
            or {}
        )

        day_key = local_time.date().isoformat()

        bucket = daily_data.setdefault(
            day_key,
            {
                "rain": 0.0,
                "rain_available": False,
                "temps": [],
                "probabilities": [],
            },
        )

        precipitation = period.get("precipitation_amount")
        if precipitation is not None:
            bucket["rain"] += float(precipitation)
            bucket["rain_available"] = True

        temperature = instant.get("air_temperature")
        if temperature is not None:
            bucket["temps"].append(float(temperature))

        probability = period.get("probability_of_precipitation")
        if probability is not None:
            bucket["probabilities"].append(float(probability))

    if nearest is None:
        raise RuntimeError("MET Norway returned no usable forecast.")

    current_details = (
        nearest.get("data", {})
        .get("instant", {})
        .get("details", {})
    )

    daily_dates = sorted(daily_data.keys())[:9]

    normalized = {
        "_provider": "MET Norway",
        "current": {
            "temperature_2m": current_details.get("air_temperature"),
            "relative_humidity_2m": current_details.get("relative_humidity"),
            "precipitation": None,
            "weather_code": None,
            "wind_speed_10m": (
                round(float(current_details["wind_speed"]) * 3.6, 2)
                if current_details.get("wind_speed") is not None
                else None
            ),
        },
        "daily": {
            "time": daily_dates,
            "precipitation_sum": [
                round(daily_data[d]["rain"], 2)
                if daily_data[d]["rain_available"] else None
                for d in daily_dates
            ],
            "temperature_2m_mean": [
                round(sum(daily_data[d]["temps"]) / len(daily_data[d]["temps"]), 2)
                if daily_data[d]["temps"] else None
                for d in daily_dates
            ],
            "precipitation_probability_max": [
                max(daily_data[d]["probabilities"])
                if daily_data[d]["probabilities"] else None
                for d in daily_dates
            ],
            "et0_fao_evapotranspiration": [
                None for _ in daily_dates
            ],
        },
    }

    _met_norway_cache[district] = (time.time(), normalized)
    return normalized


def _get_forecast(district: str, lat: float, lon: float):
    cached = _forecast_cache.get(district)

    if cached and time.time() - cached[0] < FORECAST_CACHE_SECONDS:
        return cached[1], "cached"

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": (
            "temperature_2m,relative_humidity_2m,precipitation,"
            "weather_code,wind_speed_10m"
        ),
        "daily": (
            "precipitation_sum,temperature_2m_mean,temperature_2m_max,"
            "precipitation_probability_max,et0_fao_evapotranspiration"
        ),
        "past_days": 30,
        "forecast_days": 7,
        "timezone": "Asia/Kolkata",
        "precipitation_unit": "mm",
        "temperature_unit": "celsius",
    }

    try:
        data = _get_json(
            "https://api.open-meteo.com/v1/forecast", params
        )
        data["_provider"] = "Open-Meteo"
        _forecast_cache[district] = (time.time(), data)
        return data, "fresh"

    except Exception as primary_error:
        try:
            fallback = _get_met_norway_forecast(
                district, lat, lon
            )
            return fallback, "fallback"

        except Exception as fallback_error:
            if cached:
                return cached[1], "stale_fallback"

            raise RuntimeError(
                "Primary weather provider failed: "
                f"{primary_error}. Backup provider failed: "
                f"{fallback_error}"
            ) from fallback_error


def _historical_normal(lat: float, lon: float, district: str):
    cached = _historical_cache.get(district)

    if cached and time.time() - cached[0] < HISTORICAL_CACHE_SECONDS:
        return cached[1], "cached"

    today = date.today()
    end = today - timedelta(days=6)
    start = date(end.year - 5, 1, 1)
    historical_end = date(end.year - 1, 12, 31)

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start.isoformat(),
        "end_date": historical_end.isoformat(),
        "daily": (
            "precipitation_sum,temperature_2m_mean,"
            "soil_moisture_0_to_7cm_mean"
        ),
        "timezone": "Asia/Kolkata",
        "precipitation_unit": "mm",
    }

    try:
        data = _get_json(
            "https://archive-api.open-meteo.com/v1/archive", params
        )

        daily = data.get("daily", {})
        dates = daily.get("time", [])
        rain = daily.get("precipitation_sum", [])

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

        yearly_totals = [
            round(sum(values), 2)
            for _, values in sorted(per_year.items())
            if len(values) >= 20
        ]

        normal = (
            round(sum(yearly_totals) / len(yearly_totals), 2)
            if yearly_totals else None
        )

        result = {
            "years_used": sorted(per_year.keys()),
            "yearly_seasonal_rainfall_mm": yearly_totals,
            "seasonal_31day_rainfall_normal_mm": normal,
            "soil_moisture_reference": (
                "ERA5-Land daily mean, 0-7 cm layer"
            ),
        }

        _historical_cache[district] = (time.time(), result)
        return result, "fresh"

    except Exception as exc:
        if cached:
            return cached[1], "stale_fallback"

        return {
            "years_used": [],
            "yearly_seasonal_rainfall_mm": [],
            "seasonal_31day_rainfall_normal_mm": None,
            "soil_moisture_reference": (
                "ERA5-Land daily mean, 0-7 cm layer"
            ),
            "availability": "unavailable",
            "warning": str(exc),
        }, "unavailable"


def _build_weather(district: str) -> dict[str, Any]:
    lat, lon = DISTRICTS[district]
    today = date.today()

    forecast, forecast_status = _get_forecast(
        district, lat, lon
    )

    historical, historical_status = _historical_normal(
        lat, lon, district
    )

    daily = forecast.get("daily", {})
    dates = daily.get("time", [])
    rain = daily.get("precipitation_sum", [])
    temps = daily.get("temperature_2m_mean", [])
    probs = daily.get("precipitation_probability_max", [])
    et0 = daily.get("et0_fao_evapotranspiration", [])

    observed_cutoff = today - timedelta(days=1)

    observed_indices = [
        i for i, d in enumerate(dates)
        if date.fromisoformat(d) <= observed_cutoff
    ][-30:]

    forecast_indices = [
        i for i, d in enumerate(dates)
        if date.fromisoformat(d) >= today
    ][:7]

    is_met_fallback = forecast.get("_provider") == "MET Norway"

    observed_values = [
        _safe_num(rain, i) for i in observed_indices
    ]

    # Do not calculate a 30-day total from incomplete observations.
    observed_rain = (
        None
        if is_met_fallback
        or len(observed_values) != 30
        or any(v is None for v in observed_values)
        else _sum_values(observed_values)
    )

    forecast_values = [
        _safe_num(rain, i) for i in forecast_indices
    ]

    # A 7-day total is valid only when all seven daily values exist.
    forecast_rain = (
        _sum_values(forecast_values)
        if len(forecast_values) == 7
        and all(v is not None for v in forecast_values)
        else None
    )

    observed_days = [dates[i] for i in observed_indices]

    forecast_days = [
        {
            "date": dates[i],
            "precipitation_mm": _safe_num(rain, i),
            "temperature_mean_c": _safe_num(temps, i),
            "precipitation_probability_max_pct": _safe_num(probs, i),
            "et0_mm": _safe_num(et0, i),
        }
        for i in forecast_indices
    ]

    normal = historical.get(
        "seasonal_31day_rainfall_normal_mm"
    )

    anomaly_pct = (
        round(((observed_rain - normal) / normal) * 100, 1)
        if observed_rain is not None and normal is not None and normal > 0
        else None
    )

    deficit_pct = (
        max(0.0, -anomaly_pct)
        if anomaly_pct is not None else None
    )

    if observed_rain is None:
        drought_level = "Recent rainfall unavailable"
    elif normal is None or normal <= 0:
        drought_level = "Insufficient historical baseline"
    elif deficit_pct >= 60:
        drought_level = "High rainfall deficit"
    elif deficit_pct >= 30:
        drought_level = "Elevated rainfall deficit"
    elif deficit_pct >= 15:
        drought_level = "Watch"
    else:
        drought_level = "No major rainfall deficit signal"

    if forecast_rain is None:
        flood_level = "Insufficient forecast data"
    elif forecast_rain >= 100:
        flood_level = "High rainfall watch"
    elif forecast_rain >= 50:
        flood_level = "Elevated rainfall watch"
    elif forecast_rain >= 25:
        flood_level = "Rainfall watch"
    else:
        flood_level = "No strong 7-day rainfall signal"

    current = forecast.get("current", {})

    return {
        "status": "success",
        "district": district.replace("_", " "),
        "coordinates": {
            "latitude": lat,
            "longitude": lon,
        },
        "generated_at": datetime.now().astimezone().isoformat(),

        "current_weather": {
            "temperature_c": current.get("temperature_2m"),
            "relative_humidity_pct": current.get(
                "relative_humidity_2m"
            ),
            "precipitation_mm": current.get("precipitation"),
            "wind_speed_kmh": current.get("wind_speed_10m"),
            "weather_code": current.get("weather_code"),
        },

        "recent_30day": {
            "availability": (
                "unavailable_from_forecast_provider"
                if is_met_fallback
                else "available" if observed_rain is not None
                else "incomplete_observations"
            ),
            "rainfall_mm": observed_rain,
            "period_start": (
                observed_days[0] if observed_days else None
            ),
            "period_end": (
                observed_days[-1] if observed_days else None
            ),
            "daily": [
                {
                    "date": dates[i],
                    "rainfall_mm": _safe_num(rain, i),
                    "temperature_mean_c": _safe_num(temps, i),
                }
                for i in observed_indices
            ],
        },

        "historical_comparison": historical,
        "rainfall_anomaly_pct": anomaly_pct,
        "rainfall_deficit_pct": (
            round(deficit_pct, 1)
            if deficit_pct is not None else None
        ),

        "drought_screening": {
            "level": drought_level,
            "explanation": (
                "Recent observed rainfall is unavailable from the "
                "active forecast provider. A rainfall anomaly cannot "
                "be calculated until historical observations are available."
                if observed_rain is None
                else
                "Compares recent 30-day rainfall with a same-season "
                "31-day average from completed historical years. "
                "Rainfall deficit alone does not confirm drought."
            ),
        },

        "next_7day": {
            "rainfall_data_available": forecast_rain is not None,
            "rainfall_total_mm": forecast_rain,
            "daily": forecast_days,
        },

        "flood_screening": {
            "level": flood_level,
            "explanation": (
                "A rainfall-only watch based on the next 7-day "
                "forecast total. It is not a flood prediction; "
                "terrain, antecedent wetness, river levels and "
                "satellite water extent must also be considered."
            ),
        },

        "data_sources": [
            {
                "name": f"{forecast.get('_provider', 'Open-Meteo')} Forecast API",
                "type": "weather model forecast/current conditions",
            },
            {
                "name": (
                    "Open-Meteo Historical Weather API "
                    "(ERA5/ERA5-Land reanalysis)"
                ),
                "type": "historical modelled weather reference",
            },
        ],

        "data_note": (
            "Weather values are model/reanalysis products at the "
            "district reference coordinate, not a rain-gauge average "
            "for the entire district. Historical reanalysis may be "
            "updated with a short delay."
        ),

        "weather_provider": forecast.get("_provider", "Open-Meteo"),

        "cache_status": {
            "forecast": forecast_status,
            "historical": historical_status,
        },
    }


@router.get("/{district}")
def get_district_weather(district: str):
    key = district.strip().replace(" ", "_")

    match = next(
        (
            name for name in DISTRICTS
            if name.lower() == key.lower()
        ),
        None,
    )

    if not match:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Weather coordinates unavailable for district: {district}"
            ),
        )

    cached = _result_cache.get(match)

    if cached and time.time() - cached[0] < RESULT_CACHE_SECONDS:
        result = dict(cached[1])
        result["cache_status"] = {
            **result.get("cache_status", {}),
            "overall": "cached",
        }
        return result

    try:
        result = _build_weather(match)
        result["cache_status"]["overall"] = "updated"

        _result_cache[match] = (time.time(), result)
        return result

    except Exception as exc:
        if cached:
            stale_result = dict(cached[1])
            stale_result["cache_status"] = {
                **stale_result.get("cache_status", {}),
                "overall": "stale_fallback",
            }
            stale_result["weather_warning"] = (
                "Weather provider is temporarily unavailable. "
                "Showing the last successfully retrieved weather data."
            )
            return stale_result

        raise HTTPException(
            status_code=503,
            detail=(
                "Weather provider is temporarily unavailable. "
                "Please try again later. "
                f"Technical detail: {type(exc).__name__}: {exc}"
            ),
        )

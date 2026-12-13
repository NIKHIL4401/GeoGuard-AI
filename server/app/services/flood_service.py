
from datetime import datetime, timedelta, timezone

import ee

from app.services.ee_auth import initialize_earth_engine


PROJECT_ID = "geoguard-ai-517216"
WATER_THRESHOLD_DB = -17
BASELINE_YEARS = range(2021, 2026)


def calculate_water_area(geometry, start_date, end_date):
    collection = (
        ee.ImageCollection("COPERNICUS/S1_GRD")
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(
            ee.Filter.listContains(
                "transmitterReceiverPolarisation", "VV"
            )
        )
        .select("VV")
    )

    image_count = collection.size().getInfo()

    if image_count == 0:
        return None, 0

    vv_image = collection.median()

    # Identify pixels with low VV backscatter.
    potential_water = vv_image.lt(WATER_THRESHOLD_DB)

    # Exclude areas identified as permanent water.
    permanent_water = (
        ee.Image("JRC/GSW1_4/GlobalSurfaceWater")
        .select("occurrence")
        .gte(90)
    )

    temporary_water = (
        potential_water
        .And(permanent_water.Not())
        .selfMask()
    )

    # Calculate potential water area in square kilometres.
    area_image = (
        ee.Image.pixelArea()
        .updateMask(temporary_water)
        .divide(1_000_000)
        .rename("water_area")
    )

    result = area_image.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=geometry,
        scale=30,
        maxPixels=1e10,
        bestEffort=True
    ).getInfo()

    area = result.get("water_area") or 0

    return round(area, 3), image_count


def get_flood_assessment(district_name: str):
    initialize_earth_engine()

    # Retrieve Rajasthan district boundary.
    districts = (
        ee.FeatureCollection("FAO/GAUL/2025/level2")
        .filter(ee.Filter.eq("GAUL0_NAME", "India"))
        .filter(ee.Filter.eq("GAUL1_NAME", "Rajasthan"))
        .filter(ee.Filter.eq("GAUL2_NAME", district_name))
    )

    if districts.size().getInfo() == 0:
        raise ValueError(f"District not found: {district_name}")

    geometry = districts.geometry()

    # Current 30-day observation period.
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=30)

    current_area, current_images = calculate_water_area(
        geometry,
        start_date.isoformat(),
        end_date.isoformat()
    )

    if current_area is None:
        return {
            "status": "no_data",
            "district": district_name,
            "message": "No current Sentinel-1 images found."
        }

    # Calculate historical water-area observations.
    historical_results = []

    for year in BASELINE_YEARS:
        historical_start = start_date.replace(year=year)
        historical_end = end_date.replace(year=year)

        area, image_count = calculate_water_area(
            geometry,
            historical_start.isoformat(),
            historical_end.isoformat()
        )

        if area is not None:
            historical_results.append({
                "year": year,
                "potential_water_area_sq_km": area,
                "satellite_images": image_count
            })

    # Historical baseline and anomaly.
    baseline = None
    anomaly = None
    anomaly_percentage = None

    water_status = "Insufficient Historical Data"

    # Require at least three historical observations.
    if len(historical_results) >= 3:

        baseline = round(
            sum(
                item["potential_water_area_sq_km"]
                for item in historical_results
            ) / len(historical_results),
            3
        )

        anomaly = round(current_area - baseline, 3)

        if baseline > 0:

            anomaly_percentage = round(
                (anomaly / baseline) * 100,
                2
            )

            if anomaly_percentage > 20:
                water_status = "Above Historical Baseline"

            elif anomaly_percentage < -20:
                water_status = "Below Historical Baseline"

            else:
                water_status = "Near Historical Baseline"

    return {
        "status": "success",
        "district": district_name,

        "date_range": {
            "start": start_date.isoformat(),
            "end": end_date.isoformat()
        },

        "potential_water_area_sq_km": current_area,

        "historical_baseline_sq_km": baseline,

        "water_area_anomaly_sq_km": anomaly,

        "water_area_anomaly_percentage": anomaly_percentage,

        "water_status": water_status,

        "historical_data": historical_results,

        "satellite_images": current_images,

        "satellite": "Sentinel-1 SAR",

        "method": (
            "VV backscatter threshold with permanent-water exclusion"
        ),

        "threshold_db": WATER_THRESHOLD_DB,

        "indicator_type": (
            "Historical potential surface-water anomaly screening; "
            "not validated flood prediction"
        )
    }

def get_all_flood_assessments():
    initialize_earth_engine()

    districts = (
        ee.FeatureCollection("FAO/GAUL/2025/level2")
        .filter(ee.Filter.eq("GAUL0_NAME", "India"))
        .filter(ee.Filter.eq("GAUL1_NAME", "Rajasthan"))
    )

    district_names = sorted(
        districts.aggregate_array("GAUL2_NAME").distinct().getInfo()
    )

    results = []
    failed = []

    print(f"Starting flood assessment for {len(district_names)} districts")

    for district_name in district_names:
        try:
            result = get_flood_assessment(district_name)

            if result.get("status") == "success":
                results.append(result)
                print(
                    f"Completed: {district_name} - "
                    f"{result['water_status']}"
                )
            else:
                failed.append({
                    "district": district_name,
                    "reason": result.get("message", "No data")
                })

        except Exception as error:
            failed.append({
                "district": district_name,
                "reason": str(error)
            })
            print(f"Failed: {district_name} - {error}")

    return {
        "status": "completed",
        "total_districts": len(district_names),
        "successful": len(results),
        "failed": len(failed),
        "results": results,
        "failed_districts": failed
    }

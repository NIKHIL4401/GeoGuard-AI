import ee

from datetime import date, timedelta

from app.services.drought_service import (
    initialize_earth_engine,
    get_rajasthan_district
)

COLLECTION_ID = "NASA/SMAP/SPL3SMP_E/006"
PIXEL_SCALE = 9000


def get_soil_moisture(district_name, start_date, end_date):
    """
    Return quality-filtered SMAP AM and PM surface soil-moisture
    averages for a Rajasthan district.

    Values are volumetric water content in m3/m3.
    """

    initialize_earth_engine()

    districts = get_rajasthan_district(district_name)
    geometry = districts.geometry()

    collection = (
        ee.ImageCollection(COLLECTION_ID)
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .sort("system:time_start")
    )

    def extract_daily_values(image):
        image = ee.Image(image)

        am_quality = image.select("retrieval_qual_flag_am")
        pm_quality = image.select("retrieval_qual_flag_pm")

        # NSIDC recommends retrieval quality values 0 or 8.
        am_valid = am_quality.eq(0).Or(am_quality.eq(8))
        pm_valid = pm_quality.eq(0).Or(pm_quality.eq(8))

        am_image = image.select("soil_moisture_am").updateMask(am_valid)
        pm_image = image.select("soil_moisture_pm").updateMask(pm_valid)

        am_result = am_image.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=geometry,
            scale=PIXEL_SCALE,
            maxPixels=1e9,
            tileScale=4
        )

        pm_result = pm_image.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=geometry,
            scale=PIXEL_SCALE,
            maxPixels=1e9,
            tileScale=4
        )

        return ee.Feature(None, {
            "date": ee.Date(
                image.get("system:time_start")
            ).format("YYYY-MM-dd"),
            "soil_moisture_am": am_result.get("soil_moisture_am"),
            "soil_moisture_pm": pm_result.get("soil_moisture_pm")
        })

    features = collection.map(extract_daily_values).getInfo()

    records = []

    for feature in features.get("features", []):
        properties = feature.get("properties", {})

        am = properties.get("soil_moisture_am")
        pm = properties.get("soil_moisture_pm")

        if am is None and pm is None:
            continue

        records.append({
            "date": properties.get("date"),
            "soil_moisture_am": (
                round(float(am), 4) if am is not None else None
            ),
            "soil_moisture_pm": (
                round(float(pm), 4) if pm is not None else None
            )
        })

    records.sort(key=lambda item: item["date"] or "")

    am_values = [
        item["soil_moisture_am"]
        for item in records
        if item["soil_moisture_am"] is not None
    ]

    pm_values = [
        item["soil_moisture_pm"]
        for item in records
        if item["soil_moisture_pm"] is not None
    ]

    def average(values):
        if not values:
            return None
        return round(sum(values) / len(values), 4)

    return {
        "status": "success",
        "district": district_name,
        "source": "NASA SMAP L3 Enhanced Radiometer",
        "collection": COLLECTION_ID,
        "spatial_resolution_m": PIXEL_SCALE,
        "unit": "m3/m3",
        "start_date": start_date,
        "end_date": end_date,
        "total_images": len(features.get("features", [])),
        "valid_records": len(records),
        "latest_observation": records[-1] if records else None,
        "average_soil_moisture_am": average(am_values),
        "average_soil_moisture_pm": average(pm_values),
        "records": records,
        "quality_filter": "retrieval_qual_flag values 0 or 8",
        "data_note": (
            "District averages of quality-filtered SMAP surface "
            "soil-moisture retrievals. SMAP has approximately 9 km "
            "spatial resolution and observes the surface soil layer. "
            "Missing retrievals are not replaced with estimates."
        )
    }

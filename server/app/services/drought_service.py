
import ee
import joblib
import pandas as pd

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.services.ee_auth import initialize_earth_engine as shared_ee_initializer


PROJECT_ID = "geoguard-ai-517216"

BASELINE_YEARS = range(2021, 2025)
CURRENT_YEAR = 2025


# Load the experimental ML model once when the service starts.
MODEL_PATH = (
    Path(__file__).resolve().parents[3]
    / "ml"
    / "saved_models"
    / "drought_model.pkl"
)

MODEL_ARTIFACT = joblib.load(MODEL_PATH)

DROUGHT_MODEL = MODEL_ARTIFACT["model"]
DROUGHT_ENCODER = MODEL_ARTIFACT["encoder"]
MODEL_FEATURES = MODEL_ARTIFACT["features"]


def initialize_earth_engine():
    """Initialize Google Earth Engine through the shared helper."""
    shared_ee_initializer()


def predict_vegetation_stress(ndvi, month=1):
    """Return an experimental ML vegetation-stress classification."""

    input_data = pd.DataFrame(
        [[ndvi, month]],
        columns=MODEL_FEATURES
    )

    prediction = DROUGHT_MODEL.predict(input_data)[0]
    probabilities = DROUGHT_MODEL.predict_proba(input_data)[0]

    confidence = float(max(probabilities)) * 100

    return {
        "prediction": str(
            DROUGHT_ENCODER.inverse_transform([prediction])[0]
        ),
        "confidence_percentage": round(confidence, 2),
        "model_type": "Random Forest",
        "label_type": MODEL_ARTIFACT["label_type"],
        "data_source": MODEL_ARTIFACT["data_source"]
    }


def mask_clouds(image):
    """Mask clouds and cloud shadows using Sentinel-2 SCL band."""

    scl = image.select("SCL")

    clear = (
        scl.neq(3)
        .And(scl.neq(8))
        .And(scl.neq(9))
        .And(scl.neq(10))
        .And(scl.neq(11))
    )

    return image.updateMask(clear)


def get_rajasthan_district(district_name):
    """Find a Rajasthan district using the GAUL administrative dataset."""

    districts = (
        ee.FeatureCollection("FAO/GAUL/2025/level2")
        .filter(ee.Filter.eq("GAUL0_NAME", "India"))
        .filter(ee.Filter.eq("GAUL1_NAME", "Rajasthan"))
        .filter(ee.Filter.eq("GAUL2_NAME", district_name))
    )

    if districts.size().getInfo() == 0:
        raise ValueError(f"District not found: {district_name}")

    return districts


def calculate_ndvi(geometry, year):
    """Calculate mean NDVI for January of a specified year."""

    images = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filterDate(
            f"{year}-01-01",
            f"{year}-02-01"
        )
        .filter(
            ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30)
        )
        .map(mask_clouds)
    )

    count = images.size().getInfo()

    if count == 0:
        return None, 0

    composite = images.median()

    ndvi = composite.normalizedDifference(
        ["B8", "B4"]
    ).rename("NDVI")

    result = ndvi.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geometry,
        scale=100,
        maxPixels=1e9
    ).getInfo()

    return result.get("NDVI"), count


def get_latest_satellite_visualization(district_name):
    """
    Generate district-wide Sentinel-2 median composite imagery
    using scenes available in the latest 90-day window.

    Cloud masking is disabled for this visualization function.
    """

    initialize_earth_engine()

    districts = get_rajasthan_district(district_name)
    geometry = districts.geometry()

    # Search the latest 90 days.
    today = datetime.now(timezone.utc).date()

    end_date = ee.Date(
        (today + timedelta(days=1)).isoformat()
    )

    start_date = end_date.advance(-90, "day")

    # Collect Sentinel-2 scenes intersecting the district.
    collection = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .filter(
            ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 40)
        )
        .sort("system:time_start", False)
    )

    image_count = collection.size().getInfo()

    if image_count == 0:
        raise ValueError(
            "No Sentinel-2 images found for this district "
            "in the latest 90 days."
        )

    # Keep the latest scene date for reference.
    latest_scene = ee.Image(collection.first())

    acquisition_date = ee.Date(
        latest_scene.get("system:time_start")
    ).format("YYYY-MM-dd").getInfo()

    # Combine available scenes into a district-wide composite.
    # This is not a single-date satellite photograph.
    image = collection.median().clip(geometry)

    # True-colour RGB visualization.
    rgb_image = image.visualize(
        bands=["B4", "B3", "B2"],
        min=0,
        max=3500,
        gamma=1.3
    )

    # Calculate NDVI from the same median composite.
    ndvi = image.normalizedDifference(
        ["B8", "B4"]
    ).rename("NDVI")

    ndvi_image = ndvi.visualize(
        min=-0.2,
        max=0.8,
        palette=[
            "8c510a",
            "d8b365",
            "f6e8c3",
            "c7eae5",
            "5ab4ac",
            "01665e"
        ]
    )

    # Generate Earth Engine map tile URLs.
    rgb_map = rgb_image.getMapId()
    ndvi_map = ndvi_image.getMapId()

    return {
        "status": "success",
        "district": district_name,
        "satellite": "Sentinel-2",
        "acquisition_date": acquisition_date,
        "available_images_in_window": image_count,
        "search_window_days": 90,
        "true_color_tile_url": (
            rgb_map["tile_fetcher"].url_format
        ),
        "ndvi_tile_url": (
            ndvi_map["tile_fetcher"].url_format
        ),
        "ndvi_description": (
            "NDVI derived from the 90-day Sentinel-2 median composite"
        ),
        "data_note": (
            "Median composite generated from Sentinel-2 scenes "
            "available in the latest 90-day window. "
            "Cloud masking is disabled for visualization testing. "
            "The displayed acquisition date represents the latest "
            "scene date, not a single-date composite."
        )
    }


def get_drought_assessment(district_name):

    initialize_earth_engine()

    districts = get_rajasthan_district(district_name)
    geometry = districts.geometry()

    historical_values = []
    historical_data = []

    for year in BASELINE_YEARS:
        value, count = calculate_ndvi(geometry, year)

        if value is not None:
            historical_values.append(value)

        historical_data.append({
            "year": year,
            "ndvi": value,
            "images": count
        })

    if len(historical_values) < 3:
        raise ValueError(
            "Insufficient historical satellite data"
        )

    baseline = (
        sum(historical_values) / len(historical_values)
    )

    current_ndvi, current_images = calculate_ndvi(
        geometry,
        CURRENT_YEAR
    )

    if current_ndvi is None or baseline == 0:
        raise ValueError(
            "Unable to calculate current NDVI"
        )

    anomaly = current_ndvi - baseline
    anomaly_percent = (anomaly / baseline) * 100

    if anomaly_percent <= -30:
        category = "Severe Vegetation Stress"
    elif anomaly_percent <= -20:
        category = "High Vegetation Stress"
    elif anomaly_percent <= -10:
        category = "Moderate Vegetation Stress"
    elif anomaly_percent < 0:
        category = "Mild Vegetation Stress"
    else:
        category = "No Negative Vegetation Anomaly"

    # Experimental ML prediction.
    ml_result = predict_vegetation_stress(
        ndvi=current_ndvi,
        month=1
    )

    return {
        "status": "success",
        "district": district_name,
        "current_year": CURRENT_YEAR,
        "historical_baseline": round(baseline, 4),
        "current_ndvi": round(current_ndvi, 4),
        "ndvi_anomaly": round(anomaly, 4),
        "anomaly_percentage": round(anomaly_percent, 2),
        "assessment": category,
        "ml_prediction": ml_result,
        "satellite_images": current_images,
        "historical_data": historical_data,
        "satellite": "Sentinel-2",
        "indicator_type": (
            "Rule-based vegetation stress indicator "
            "with experimental ML classification"
        )
    }


def get_all_drought_assessments():

    initialize_earth_engine()

    districts = (
        ee.FeatureCollection("FAO/GAUL/2025/level2")
        .filter(ee.Filter.eq("GAUL0_NAME", "India"))
        .filter(ee.Filter.eq("GAUL1_NAME", "Rajasthan"))
    )

    district_names = (
        districts.aggregate_array("GAUL2_NAME")
        .distinct()
        .sort()
        .getInfo()
    )

    results = []
    failed = []

    print(
        f"Starting assessment for {len(district_names)} districts"
    )

    for district_name in district_names:
        try:
            print(f"Processing: {district_name}")

            assessment = get_drought_assessment(
                district_name
            )

            results.append(assessment)

            print(
                f"Completed: {district_name} - "
                f"Rule-based: {assessment['assessment']} | "
                f"ML: {assessment['ml_prediction']['prediction']}"
            )

        except Exception as error:
            failed.append({
                "district": district_name,
                "error": str(error)
            })

            print(
                f"Failed: {district_name} - {error}"
            )

    return {
        "status": "completed",
        "total_districts": len(district_names),
        "successful": len(results),
        "failed": len(failed),
        "results": results,
        "failed_districts": failed
    }

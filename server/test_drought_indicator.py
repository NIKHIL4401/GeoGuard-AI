
import ee

ee.Initialize(project="geoguard-ai-517216")

DISTRICT = "Jaipur"
BASELINE_YEARS = range(2021, 2025)
CURRENT_YEAR = 2025

districts = (
    ee.FeatureCollection("FAO/GAUL/2025/level2")
    .filter(ee.Filter.eq("GAUL0_NAME", "India"))
    .filter(ee.Filter.eq("GAUL1_NAME", "Rajasthan"))
    .filter(ee.Filter.eq("GAUL2_NAME", DISTRICT))
)

if districts.size().getInfo() == 0:
    raise ValueError(f"District not found: {DISTRICT}")

geometry = districts.geometry()


def calculate_ndvi(year):
    images = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filterDate(f"{year}-01-01", f"{year}-02-01")
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30))
    )

    count = images.size().getInfo()

    if count == 0:
        return None, 0

    def mask_clouds(image):
        scl = image.select("SCL")

        clear = (
            scl.neq(3)
            .And(scl.neq(8))
            .And(scl.neq(9))
            .And(scl.neq(10))
            .And(scl.neq(11))
        )

        return image.updateMask(clear)

    composite = images.map(mask_clouds).median()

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


# Calculate historical baseline
historical_values = []

for year in BASELINE_YEARS:
    value, count = calculate_ndvi(year)

    print(f"{year}: NDVI={value}, images={count}")

    if value is not None:
        historical_values.append(value)

if len(historical_values) < 3:
    raise ValueError("Insufficient historical data for baseline")

baseline = sum(historical_values) / len(historical_values)

# Calculate current NDVI
current_ndvi, current_images = calculate_ndvi(CURRENT_YEAR)

if current_ndvi is None or baseline == 0:
    raise ValueError("Unable to calculate current NDVI or baseline")

# Calculate relative anomaly
anomaly = current_ndvi - baseline
anomaly_percent = (anomaly / baseline) * 100

# Preliminary vegetation-stress classification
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

print("\n----- DROUGHT INDICATOR -----")
print("District:", DISTRICT)
print("Historical baseline:", round(baseline, 4))
print("Current NDVI:", round(current_ndvi, 4))
print("NDVI anomaly:", round(anomaly, 4))
print("Anomaly percentage:", round(anomaly_percent, 2), "%")
print("Current satellite images:", current_images)
print("Assessment:", category)

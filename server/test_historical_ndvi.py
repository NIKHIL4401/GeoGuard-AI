
import ee

ee.Initialize(project="geoguard-ai-517216")

districts = (
    ee.FeatureCollection("FAO/GAUL/2025/level2")
    .filter(ee.Filter.eq("GAUL0_NAME", "India"))
    .filter(ee.Filter.eq("GAUL1_NAME", "Rajasthan"))
    .filter(ee.Filter.eq("GAUL2_NAME", "Jaipur"))
)

geometry = districts.geometry()


def mask_clouds(image):
    # Sentinel-2 Scene Classification Layer
    scl = image.select("SCL")

    # Remove cloud shadow, clouds, cirrus and snow
    clear = (
        scl.neq(3)
        .And(scl.neq(8))
        .And(scl.neq(9))
        .And(scl.neq(10))
        .And(scl.neq(11))
    )

    return image.updateMask(clear)


def calculate_ndvi(year):
    images = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filterDate(f"{year}-01-01", f"{year}-02-01")
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30))
        .map(mask_clouds)
    )

    count = images.size().getInfo()

    if count == 0:
        return {
            "year": year,
            "images": 0,
            "ndvi": None
        }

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

    return {
        "year": year,
        "images": count,
        "ndvi": result.get("NDVI")
    }


for year in range(2021, 2026):
    print(calculate_ndvi(year))


import ee
import pandas as pd
from pathlib import Path

PROJECT_ID = "geoguard-ai-517216"
START_YEAR = 2021
END_YEAR = 2025

BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_FILE = BASE_DIR / "data" / "raw" / "drought_training_data.csv"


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


def collect_monthly_ndvi(geometry, year, month):
    start = ee.Date.fromYMD(year, month, 1)
    end = start.advance(1, "month")

    images = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(geometry)
        .filterDate(start, end)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30))
        .map(mask_clouds)
    )

    count = images.size().getInfo()

    if count == 0:
        return None, 0

    ndvi = images.median().normalizedDifference(
        ["B8", "B4"]
    ).rename("NDVI")

    result = ndvi.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geometry,
        scale=100,
        maxPixels=1e10,
        bestEffort=True
    ).getInfo()

    return result.get("NDVI"), count


def main():
    ee.Initialize(project=PROJECT_ID)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    if OUTPUT_FILE.exists():
        dataframe = pd.read_csv(OUTPUT_FILE)
        records = dataframe.to_dict("records")
        completed = {
            (row["district"], int(row["year"]), int(row["month"]))
            for row in records
        }
        print(f"Resuming. Existing observations: {len(records)}")
    else:
        records = []
        completed = set()

    districts = (
        ee.FeatureCollection("FAO/GAUL/2025/level2")
        .filter(ee.Filter.eq("GAUL0_NAME", "India"))
        .filter(ee.Filter.eq("GAUL1_NAME", "Rajasthan"))
    )

    features = districts.getInfo()["features"]

    for index, feature in enumerate(features, start=1):
        district = feature["properties"]["GAUL2_NAME"]
        geometry = ee.Feature(feature).geometry()

        print(f"\n[{index}/{len(features)}] {district}")

        for year in range(START_YEAR, END_YEAR + 1):
            for month in range(1, 13):

                key = (district, year, month)

                if key in completed:
                    continue

                try:
                    ndvi, image_count = collect_monthly_ndvi(
                        geometry, year, month
                    )

                    if ndvi is not None:
                        records.append({
                            "district": district,
                            "year": year,
                            "month": month,
                            "ndvi": round(float(ndvi), 5),
                            "satellite_images": image_count
                        })

                        print(
                            f"  {year}-{month:02d}: "
                            f"NDVI={ndvi:.4f}"
                        )
                    else:
                        print(f"  {year}-{month:02d}: No images")

                    # Mark even no-image months as completed
                    # in memory only. They can be retried after restart.

                    completed.add(key)

                except Exception as error:
                    print(
                        f"  Failed {year}-{month:02d}: {error}"
                    )

                # Save after every month
                pd.DataFrame(records).to_csv(
                    OUTPUT_FILE, index=False
                )

    print("\nCollection finished.")
    print(f"Total observations: {len(records)}")
    print(f"CSV saved at: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

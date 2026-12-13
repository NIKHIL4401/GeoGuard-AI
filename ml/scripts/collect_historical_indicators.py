import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from datetime import date

import ee
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "ml" / "data" / "processed" / "drought_combined_dataset.csv"
OUTPUT = ROOT / "ml" / "data" / "processed" / "historical_multi_indicator_dataset.csv"

PROJECT = "geoguard-ai-517216"
DISTRICTS = {
    "Ajmer": (26.4499, 74.6399),
    "Alwar": (27.5530, 76.6346),
    "Banswara": (23.5461, 74.4340),
    "Baran": (25.1011, 76.5132),
    "Barmer": (25.7532, 71.4181),
    "Bharatpur": (27.2152, 77.5030),
    "Bhilwara": (25.3407, 74.6313),
}

def fetch_power(district, lat, lon, year):
    params = {
        "parameters": "PRECTOTCORR,T2M,T2M_MAX,T2M_MIN",
        "community": "AG",
        "longitude": lon,
        "latitude": lat,
        "start": f"{year}0101",
        "end": f"{year}1231",
        "format": "JSON",
    }
    url = "https://power.larc.nasa.gov/api/temporal/daily/point?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent": "GeoGuardAI/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read().decode("utf-8"))

    parameters = payload["properties"]["parameter"]
    daily = []
    for day in parameters["PRECTOTCORR"]:
        values = {}
        for key in ("PRECTOTCORR", "T2M", "T2M_MAX", "T2M_MIN"):
            value = parameters[key].get(day)
            values[key] = None if value is None or float(value) <= -900 else float(value)
        daily.append({"date": pd.to_datetime(day, format="%Y%m%d"), **values})

    frame = pd.DataFrame(daily)
    frame["year"] = frame["date"].dt.year
    frame["month"] = frame["date"].dt.month
    output = []
    for (y, m), group in frame.groupby(["year", "month"]):
        rain = group["PRECTOTCORR"].dropna()
        output.append({
            "district": district, "year": int(y), "month": int(m),
            "rainfall_mm": round(float(rain.sum()), 2) if len(rain) else None,
            "temperature_mean_c": group["T2M"].mean(),
            "temperature_max_c": group["T2M_MAX"].mean(),
            "temperature_min_c": group["T2M_MIN"].mean(),
            "rainfall_valid_days": int(rain.count()),
            "power_source": "NASA POWER daily point data",
        })
    return output

def collect_smap():
    ee.Initialize(project=PROJECT)

    boundaries = ee.FeatureCollection("FAO/GAUL/2025/level2")
    features = []
    for district in DISTRICTS:
        match = boundaries.filter(
            ee.Filter.eq("GAUL0_NAME", "India")
        ).filter(
            ee.Filter.eq("GAUL1_NAME", "Rajasthan")
        ).filter(
            ee.Filter.eq("GAUL2_NAME", district)
        )
        if match.size().getInfo() == 0:
            print("Boundary not found:", district)
            continue
        features.append(ee.Feature(match.first()).set("district", district))

    district_fc = ee.FeatureCollection(features)
    collection = ee.ImageCollection("NASA/SMAP/SPL3SMP_E/006")
    results = []

    for year in range(2021, 2026):
        for month in range(1, 13):
            start = date(year, month, 1)
            end = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
            start_text = start.isoformat()
            end_text = end.isoformat()

            monthly = collection.filterDate(start_text, end_text)

            def quality_mask(image):
                am_flag = image.select("retrieval_qual_flag_am")
                pm_flag = image.select("retrieval_qual_flag_pm")
                am_ok = am_flag.eq(0).Or(am_flag.eq(8))
                pm_ok = pm_flag.eq(0).Or(pm_flag.eq(8))
                am = image.select("soil_moisture_am").updateMask(am_ok).rename("sm_am")
                pm = image.select("soil_moisture_pm").updateMask(pm_ok).rename("sm_pm")
                return ee.Image.cat([am, pm])

            image_count = monthly.size().getInfo()
            if image_count == 0:
                for district in DISTRICTS:
                    results.append({
                        "district": district, "year": year, "month": month,
                        "soil_moisture_am_m3m3": None,
                        "soil_moisture_pm_m3m3": None,
                        "smap_images": 0,
                    })
                continue

            composite = monthly.map(quality_mask).mean()
            reduced = composite.reduceRegions(
                collection=district_fc,
                reducer=ee.Reducer.mean(),
                scale=9000,
            ).getInfo()

            found = set()
            for feature in reduced["features"]:
                props = feature["properties"]
                district = props.get("district")
                if district not in DISTRICTS:
                    continue
                found.add(district)
                results.append({
                    "district": district, "year": year, "month": month,
                    "soil_moisture_am_m3m3": props.get("sm_am"),
                    "soil_moisture_pm_m3m3": props.get("sm_pm"),
                    "smap_images": image_count,
                })

            for district in DISTRICTS:
                if district not in found:
                    results.append({
                        "district": district, "year": year, "month": month,
                        "soil_moisture_am_m3m3": None,
                        "soil_moisture_pm_m3m3": None,
                        "smap_images": image_count,
                    })

            print(f"SMAP completed: {year}-{month:02d} ({image_count} images)")

    return results

def main():
    print("Loading existing satellite NDVI data...")
    ndvi = pd.read_csv(INPUT)
    ndvi = ndvi[ndvi["data_source"].astype(str).str.lower() == "satellite"].copy()
    ndvi = ndvi[ndvi["district"].isin(DISTRICTS)].copy()
    ndvi = ndvi[["district", "year", "month", "ndvi", "satellite_images"]]
    ndvi["year"] = ndvi["year"].astype(int)
    ndvi["month"] = ndvi["month"].astype(int)

    power_rows = []
    for district, (lat, lon) in DISTRICTS.items():
        for year in range(2021, 2026):
            print(f"NASA POWER: {district}, {year}")
            power_rows.extend(fetch_power(district, lat, lon, year))
            time.sleep(0.4)

    power = pd.DataFrame(power_rows)
    print("NASA POWER extraction complete:", len(power), "monthly records")

    print("Starting SMAP extraction. This may take several minutes...")
    smap = pd.DataFrame(collect_smap())

    grid = pd.MultiIndex.from_product(
        [DISTRICTS.keys(), range(2021, 2026), range(1, 13)],
        names=["district", "year", "month"]
    ).to_frame(index=False)

    result = grid.merge(ndvi, on=["district", "year", "month"], how="left")
    result = result.merge(power, on=["district", "year", "month"], how="left")
    result = result.merge(smap, on=["district", "year", "month"], how="left")

    result["ndvi_source"] = result["ndvi"].apply(
        lambda x: "Sentinel-2 satellite" if pd.notna(x) else "Missing"
    )
    result["soil_moisture_source"] = "NASA SMAP L3 Enhanced"
    result["record_type"] = "Historical environmental observation; not verified drought label"

    result = result.sort_values(["district", "year", "month"])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT, index=False)

    print("\n========== DATASET SUMMARY ==========")
    print("Output:", OUTPUT)
    print("Rows:", len(result))
    print("Districts:", result["district"].nunique())
    print("Period: 2021-2025")
    print("\nAvailable values:")
    for column in [
        "ndvi", "rainfall_mm", "temperature_mean_c",
        "temperature_max_c", "temperature_min_c",
        "soil_moisture_am_m3m3", "soil_moisture_pm_m3m3"
    ]:
        print(f"{column}: {result[column].notna().sum()} / {len(result)}")
    print("\nDataset saved. Missing values have NOT been fabricated.")

if __name__ == "__main__":
    main()

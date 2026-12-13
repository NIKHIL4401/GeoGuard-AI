import pandas as pd
import random
import hashlib
from pathlib import Path
import calendar

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "processed" / "historical_multi_indicator_dataset.csv"
OUTPUT = ROOT / "data" / "processed" / "historical_multi_indicator_33_district_demo.csv"

REAL_DISTRICTS = [
    "Ajmer", "Alwar", "Banswara", "Baran",
    "Barmer", "Bharatpur", "Bhilwara"
]

ALL_DISTRICTS = [
    "Jaipur", "Jodhpur", "Jaisalmer", "Barmer", "Bikaner",
    "Kota", "Udaipur", "Ajmer", "Alwar", "Bharatpur",
    "Sikar", "Pali", "Churu", "Jhunjhunu", "Nagaur",
    "Tonk", "Bundi", "Bhilwara", "Chittorgarh", "Dungarpur",
    "Banswara", "Jalore", "Sirohi", "Dausa", "Karauli",
    "Dholpur", "Sawai_Madhopur", "Rajsamand", "Pratapgarh",
    "Baran", "Jhalawar", "Dudu", "Kekri"
]

METRICS = [
    "ndvi", "rainfall_mm", "temperature_mean_c",
    "temperature_max_c", "temperature_min_c",
    "soil_moisture_am_m3m3", "soil_moisture_pm_m3m3"
]

def stable_rng(district, year, month):
    key = f"{district}-{year}-{month}".encode()
    seed = int(hashlib.sha256(key).hexdigest()[:12], 16)
    return random.Random(seed)

def main():
    if not SOURCE.exists():
        raise FileNotFoundError(f"Source dataset not found: {SOURCE}")

    source = pd.read_csv(SOURCE)
    real = source[source["district"].isin(REAL_DISTRICTS)].copy()

    if real["district"].nunique() != 7:
        raise ValueError("Expected original data for all 7 real districts.")

    print("Original records:", len(real))
    print("Original districts:", sorted(real["district"].unique()))

    # Reference patterns from the original seven districts.
    year_month_medians = real.groupby(["year", "month"])[METRICS].median()
    month_medians = real.groupby("month")[METRICS].median()

    # Keep the original seven districts unchanged.
    real["data_quality"] = "REAL_COLLECTED_DATA"
    real["record_type"] = "Original satellite/API observations"

    demo_rows = []
    for district in ALL_DISTRICTS:
        if district in REAL_DISTRICTS:
            continue

        for year in range(2021, 2026):
            for month in range(1, 13):
                reference = year_month_medians.loc[(year, month)].copy()
                rng = stable_rng(district, year, month)

                # Fallback only for a missing reference NDVI.
                if pd.isna(reference["ndvi"]):
                    reference["ndvi"] = month_medians.loc[month, "ndvi"]

                row = {
                    "district": district,
                    "year": year,
                    "month": month,
                    "satellite_images": 0,
                    "rainfall_valid_days": None,
                    "smap_images": 0,
                    "data_quality": "SYNTHETIC_DEMO_ONLY",
                    "record_type": "Synthetic demo; not a real observation",
                    "ndvi_source": "Synthetic demo; not Sentinel-2",
                    "power_source": "Synthetic demo; not NASA POWER",
                    "soil_moisture_source": "Synthetic demo; not NASA SMAP",
                }

                for metric in METRICS:
                    value = reference[metric]
                    if pd.isna(value):
                        row[metric] = None
                        continue

                    value = float(value)

                    if metric == "ndvi":
                        value += rng.uniform(-0.025, 0.025)
                        value = max(-1.0, min(1.0, value))
                    elif metric == "rainfall_mm":
                        value *= rng.uniform(0.85, 1.15)
                        value = max(0.0, value)
                    elif metric.startswith("temperature_"):
                        value += rng.uniform(-0.8, 0.8)
                    elif metric.startswith("soil_moisture_"):
                        value += rng.uniform(-0.015, 0.015)
                        value = max(0.0, min(1.0, value))

                    row[metric] = round(value, 5)

                demo_rows.append(row)

    demo = pd.DataFrame(demo_rows)

    # Preserve all original columns and align demo columns.
    for column in real.columns:
        if column not in demo.columns:
            demo[column] = None

    for column in demo.columns:
        if column not in real.columns:
            real[column] = None

    result = pd.concat([real, demo], ignore_index=True)
    result = result.sort_values(
        ["district", "year", "month"]
    ).reset_index(drop=True)

    result.to_csv(OUTPUT, index=False)

    print("\n========== FINAL DEMO DATASET ==========")
    print("Saved:", OUTPUT)
    print("Total records:", len(result))
    print("Total districts:", result["district"].nunique())
    print("Real records:", (result["data_quality"] == "REAL_COLLECTED_DATA").sum())
    print("Demo records:", (result["data_quality"] == "SYNTHETIC_DEMO_ONLY").sum())
    print("Duplicate district-month rows:", result.duplicated(["district", "year", "month"]).sum())
    print("\nDistrict-wise data type:")
    print(result.groupby(["district", "data_quality"]).size().to_string())
    print("\nMetric availability:")
    print(result[METRICS].notna().sum().to_string())

    assert len(result) == 1980, "Expected 1,980 monthly records."
    assert result["district"].nunique() == 33, "Expected 33 districts."
    assert result.duplicated(["district", "year", "month"]).sum() == 0
    print("\nVALIDATION PASSED")

if __name__ == "__main__":
    main()

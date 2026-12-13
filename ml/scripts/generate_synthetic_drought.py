import pandas as pd
import numpy as np
from pathlib import Path

rng = np.random.default_rng(42)

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"

REAL_FILE = RAW_DIR / "drought_training_data.csv"
SYNTHETIC_FILE = RAW_DIR / "synthetic_drought_data.csv"

YEARS = range(2021, 2026)

ALL_DISTRICTS = [
    "Ajmer", "Alwar", "Banswara", "Baran", "Barmer",
    "Bharatpur", "Bhilwara", "Bikaner", "Bundi",
    "Chittaurgarh", "Churu", "Dausa", "Dhaulpur",
    "Dungarpur", "Ganganagar", "Hanumangarh", "Jaipur",
    "Jaisalmer", "Jalor", "Jhalawar", "Jhunjhunun",
    "Jodhpur", "Karauli", "Kota", "Nagaur", "Pali",
    "Pratapgarh", "Raj Samand", "Sawai Madhopur",
    "Sikar", "Sirohi", "Tonk", "Udaipur"
]

real = pd.read_csv(REAL_FILE)
real["data_source"] = "satellite"

real_keys = set(zip(real.district, real.year, real.month))
monthly_profile = real.groupby("month").ndvi.median().to_dict()
overall_median = float(real.ndvi.median())

records = []

for district in ALL_DISTRICTS:
    district_data = real[real.district == district]

    district_median = (
        float(district_data.ndvi.median())
        if not district_data.empty else overall_median
    )

    anchors = {}
    for month in [1, 3, 8, 12]:
        values = district_data.loc[
            district_data.month == month, "ndvi"
        ].dropna()

        if not values.empty:
            anchors[month] = float(values.median())
        else:
            anchors[month] = float(
                monthly_profile.get(month, district_median)
            )

    extended_x = np.array([0, 1, 3, 8, 12, 13])
    extended_y = np.array([
        anchors[12], anchors[1], anchors[3],
        anchors[8], anchors[12], anchors[1]
    ])

    for year in YEARS:
        year_effect = rng.normal(0, 0.012)

        for month in range(1, 13):
            if (district, year, month) in real_keys:
                continue

            base_ndvi = np.interp(month, extended_x, extended_y)
            noise = rng.normal(0, 0.018)

            ndvi = np.clip(
                base_ndvi + year_effect + noise, 0.05, 0.85
            )

            records.append({
                "district": district,
                "year": year,
                "month": month,
                "ndvi": round(float(ndvi), 5),
                "satellite_images": 0,
                "data_source": "synthetic"
            })

synthetic = pd.DataFrame(records)
synthetic.to_csv(SYNTHETIC_FILE, index=False)

print("Synthetic dataset generated.")
print("Real observations:", len(real))
print("Synthetic records:", len(synthetic))
print("Districts covered:", len(ALL_DISTRICTS))
print("Total records:", len(real) + len(synthetic))
print("Saved:", SYNTHETIC_FILE)

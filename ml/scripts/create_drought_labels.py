
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = BASE_DIR / "data" / "processed" / "drought_combined_dataset.csv"
OUTPUT_FILE = BASE_DIR / "data" / "processed" / "drought_labelled_dataset.csv"

df = pd.read_csv(INPUT_FILE)

# Calculate each district's average NDVI
district_baseline = df.groupby("district")["ndvi"].transform("mean")

df["ndvi_baseline"] = district_baseline

df["ndvi_anomaly_pct"] = (
    (df["ndvi"] - df["ndvi_baseline"])
    / df["ndvi_baseline"]
) * 100

def classify_stress(value):
    if value <= -30:
        return "Severe"
    elif value <= -20:
        return "High"
    elif value <= -10:
        return "Moderate"
    elif value < 0:
        return "Mild"
    else:
        return "Low"

df["drought_category"] = df["ndvi_anomaly_pct"].apply(
    classify_stress
)

df["label_type"] = "Experimental rule-derived label"

df.to_csv(OUTPUT_FILE, index=False)

print("Experimental drought labels created.")
print("\nCategory distribution:")
print(df["drought_category"].value_counts())

print("\nSource distribution:")
print(df.groupby(["data_source", "drought_category"]).size())

print("\nSaved:", OUTPUT_FILE)

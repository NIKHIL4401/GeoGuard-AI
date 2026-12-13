import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

REAL_FILE = RAW_DIR / "drought_training_data.csv"
SYNTHETIC_FILE = RAW_DIR / "synthetic_drought_data.csv"
OUTPUT_FILE = PROCESSED_DIR / "drought_combined_dataset.csv"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

real = pd.read_csv(REAL_FILE)
synthetic = pd.read_csv(SYNTHETIC_FILE)

real["data_source"] = "satellite"
synthetic["data_source"] = "synthetic"

combined = pd.concat([real, synthetic], ignore_index=True)

combined = combined.drop_duplicates(
    subset=["district", "year", "month"],
    keep="first"
)

combined = combined.sort_values(
    ["district", "year", "month"]
)

combined.to_csv(OUTPUT_FILE, index=False)

print("Dataset preparation completed.")
print("Real rows:", len(real))
print("Synthetic rows:", len(synthetic))
print("Combined rows:", len(combined))
print("Districts:", combined["district"].nunique())
print("\nSource distribution:")
print(combined["data_source"].value_counts())
print("\nDuplicate keys:", combined.duplicated(
    ["district", "year", "month"]
).sum())
print("Saved:", OUTPUT_FILE)

import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

INPUT_FILE = BASE_DIR / "data" / "processed" / "drought_combined_dataset.csv"
OUTPUT_FILE = BASE_DIR / "data" / "processed" / "satellite_drought_experiment.csv"

BASELINE_START = 2021
BASELINE_END = 2023
EVALUATION_START = 2024
EVALUATION_END = 2025
REQUIRED_BASELINE_YEARS = 3

if not INPUT_FILE.exists():
    raise FileNotFoundError(f"Input dataset not found: {INPUT_FILE}")

df = pd.read_csv(INPUT_FILE)

required_columns = {"district", "year", "month", "ndvi", "data_source"}
missing_columns = required_columns - set(df.columns)

if missing_columns:
    raise ValueError(f"Missing required columns: {sorted(missing_columns)}")

# Keep genuine satellite observations only.
satellite = df[df["data_source"] == "satellite"].copy()

satellite["year"] = pd.to_numeric(satellite["year"], errors="coerce")
satellite["month"] = pd.to_numeric(satellite["month"], errors="coerce")
satellite["ndvi"] = pd.to_numeric(satellite["ndvi"], errors="coerce")

satellite = satellite.dropna(
    subset=["district", "year", "month", "ndvi"]
)

satellite["year"] = satellite["year"].astype(int)
satellite["month"] = satellite["month"].astype(int)

if not satellite["month"].between(1, 12).all():
    raise ValueError("Invalid month values found.")

if satellite.duplicated(["district", "year", "month"]).any():
    raise ValueError("Duplicate satellite district-year-month records found.")

# Baseline: district + calendar month, using 2021-2023 only.
baseline_data = satellite[
    satellite["year"].between(BASELINE_START, BASELINE_END)
].copy()

baseline = (
    baseline_data
    .groupby(["district", "month"])
    .agg(
        ndvi_baseline=("ndvi", "mean"),
        baseline_observations=("ndvi", "count"),
        baseline_years=("year", "nunique")
    )
    .reset_index()
)

# Require observations from all three baseline years.
baseline = baseline[
    baseline["baseline_years"] == REQUIRED_BASELINE_YEARS
].copy()

if baseline.empty:
    raise ValueError("No complete district-month baselines found.")

# Evaluation: 2024-2025 only.
evaluation = satellite[
    satellite["year"].between(EVALUATION_START, EVALUATION_END)
].copy()

experiment = evaluation.merge(
    baseline,
    on=["district", "month"],
    how="inner",
    validate="many_to_one"
)

if experiment.empty:
    raise ValueError("No evaluation records have a complete baseline.")

if (experiment["ndvi_baseline"] == 0).any():
    raise ValueError("Zero NDVI baseline found; anomaly cannot be calculated.")

experiment["ndvi_anomaly_pct"] = (
    (experiment["ndvi"] - experiment["ndvi_baseline"])
    / experiment["ndvi_baseline"]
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
    return "Low"

experiment["drought_category"] = experiment[
    "ndvi_anomaly_pct"
].apply(classify_stress)

experiment["label_type"] = (
    "Experimental NDVI anomaly rule; not verified drought ground truth"
)

experiment["baseline_period"] = "2021-2023"
experiment["evaluation_period"] = "2024-2025"
experiment["data_source"] = "satellite"

experiment = experiment.sort_values(
    ["district", "year", "month"]
).reset_index(drop=True)

columns = [
    "district",
    "year",
    "month",
    "ndvi",
    "ndvi_baseline",
    "ndvi_anomaly_pct",
    "drought_category",
    "baseline_observations",
    "baseline_years",
    "baseline_period",
    "evaluation_period",
    "data_source",
    "label_type"
]

experiment = experiment[columns]
experiment.to_csv(OUTPUT_FILE, index=False)

# Audit summary
print("\n========== SATELLITE DROUGHT EXPERIMENT ==========")
print("Input satellite records:", len(satellite))
print("Baseline records (2021-2023):", len(baseline_data))
print("Complete district-month baselines:", len(baseline))
print("Evaluation records (2024-2025):", len(evaluation))
print("Eligible experimental records:", len(experiment))
print("Excluded evaluation records:", len(evaluation) - len(experiment))
print("Districts represented:", experiment["district"].nunique())

print("\nCATEGORY DISTRIBUTION:")
print(experiment["drought_category"].value_counts().to_string())

print("\nDISTRICT DISTRIBUTION:")
print(experiment.groupby("district").size().to_string())

print("\nMISSING VALUES:")
print(experiment.isnull().sum().to_string())

print("\nSaved:", OUTPUT_FILE)
print("\nNOTE: These are experimental NDVI-anomaly labels,")
print("not independently verified drought-event labels.")

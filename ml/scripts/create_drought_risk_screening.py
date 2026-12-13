import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "processed" / "historical_multi_indicator_33_district_demo.csv"
OUTPUT = ROOT / "data" / "processed" / "drought_risk_screening_33_district_demo.csv"

METRICS = [
    "ndvi", "rainfall_mm", "temperature_mean_c",
    "soil_moisture_am_m3m3"
]

WEIGHTS = {
    "ndvi": 0.35,
    "rainfall_mm": 0.30,
    "soil_moisture_am_m3m3": 0.25,
    "temperature_mean_c": 0.10
}

def component_score(current, baseline, metric):
    if pd.isna(current) or pd.isna(baseline):
        return None

    if metric == "ndvi":
        if abs(baseline) < 0.05:
            return None
        deficit = max(0, (baseline - current) / abs(baseline) * 100)
        return min(100, deficit / 30 * 100)

    if metric == "rainfall_mm":
        if baseline <= 1:
            return None
        deficit = max(0, (baseline - current) / baseline * 100)
        return min(100, deficit / 50 * 100)

    if metric == "soil_moisture_am_m3m3":
        if baseline <= 0:
            return None
        deficit = max(0, (baseline - current) / baseline * 100)
        return min(100, deficit / 30 * 100)

    if metric == "temperature_mean_c":
        excess = max(0, current - baseline)
        return min(100, excess / 5 * 100)

    return None

def classify(score):
    if pd.isna(score):
        return "Insufficient data"
    if score < 25:
        return "Low"
    if score < 50:
        return "Moderate"
    if score < 75:
        return "High"
    return "Severe"

def main():
    if not SOURCE.exists():
        raise FileNotFoundError(SOURCE)

    df = pd.read_csv(SOURCE)
    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)

    # Reference: median of 2021-2023 for each district and calendar month.
    baseline_data = df[df["year"].between(2021, 2023)].copy()
    keys = ["district", "month"]

    medians = (
        baseline_data.groupby(keys)[METRICS]
        .median()
        .add_suffix("_baseline")
        .reset_index()
    )

    counts = (
        baseline_data.groupby(keys)[METRICS]
        .count()
        .add_suffix("_baseline_n")
        .reset_index()
    )

    result = df.merge(medians, on=keys, how="left")
    result = result.merge(counts, on=keys, how="left")

    component_columns = {
        "ndvi": "ndvi_component_score",
        "rainfall_mm": "rainfall_component_score",
        "soil_moisture_am_m3m3": "soil_moisture_component_score",
        "temperature_mean_c": "temperature_component_score"
    }

    for metric, output_column in component_columns.items():
        baseline_column = f"{metric}_baseline"
        count_column = f"{metric}_baseline_n"

        result[output_column] = result.apply(
            lambda row: component_score(
                row[metric],
                row[baseline_column],
                metric
            ) if row[count_column] >= 2 else None,
            axis=1
        )

    def calculate_risk(row):
        # Only 2024-2025 are assessment years.
        if row["year"] < 2024:
            return pd.Series([None, 0, "BASELINE_REFERENCE"])

        available = []
        for metric, weight in WEIGHTS.items():
            component = component_columns[metric]
            value = row[component]
            if pd.notna(value):
                available.append((float(value), weight))

        if len(available) < 2:
            return pd.Series([None, len(available), "INSUFFICIENT_INDICATORS"])

        total_weight = sum(weight for _, weight in available)
        score = sum(value * weight for value, weight in available) / total_weight

        return pd.Series([
            round(score, 2),
            len(available),
            "ASSESSMENT"
        ])

    result[["drought_risk_score", "available_indicators", "assessment_period"]] = (
        result.apply(calculate_risk, axis=1)
    )

    result["drought_risk_category"] = result["drought_risk_score"].apply(classify)
    result["risk_method"] = "Experimental weighted environmental anomaly screening"
    result["risk_is_validated_prediction"] = False

    result.to_csv(OUTPUT, index=False)

    assessment = result[result["year"].between(2024, 2025)]

    print("\n========== DROUGHT RISK SCREENING ==========")
    print("Saved:", OUTPUT)
    print("Total records:", len(result))
    print("Assessment records (2024-2025):", len(assessment))
    print("Scored assessment records:", assessment["drought_risk_score"].notna().sum())
    print("Insufficient assessment records:", assessment["drought_risk_score"].isna().sum())

    print("\nRisk category distribution:")
    print(assessment["drought_risk_category"].value_counts().to_string())

    print("\nDistrict-wise scored records:")
    print(
        assessment.groupby("district")["drought_risk_score"]
        .agg(["count", "mean", "max"])
        .round(2).to_string()
    )

    print("\nData quality distribution:")
    print(assessment.groupby("data_quality").size().to_string())

    print("\nSample assessment records:")
    print(
        assessment[[
            "district", "year", "month", "drought_risk_score",
            "drought_risk_category", "available_indicators",
            "data_quality"
        ]].head(12).to_string(index=False)
    )

    print("\nNote: Experimental screening score, not validated drought prediction.")

if __name__ == "__main__":
    main()

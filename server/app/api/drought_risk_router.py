from pathlib import Path
import json

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

router = APIRouter(
    prefix="/api/drought-risk",
    tags=["Drought Risk Screening"]
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_FILE = (
    PROJECT_ROOT
    / "ml"
    / "data"
    / "processed"
    / "drought_risk_screening_33_district_demo.csv"
)

@router.get("/results")
def get_drought_risk_results(
    district: str | None = Query(default=None),
    year: int | None = Query(default=None, ge=2024, le=2025)
):
    if not DATA_FILE.exists():
        raise HTTPException(
            status_code=404,
            detail="Drought risk screening dataset not found."
        )

    try:
        df = pd.read_csv(DATA_FILE, encoding="utf-8-sig")

        # Only assessment years; baseline years are excluded.
        df = df[df["year"].between(2024, 2025)].copy()

        if district:
            df = df[
                df["district"].str.strip().str.lower()
                == district.strip().lower()
            ]

        if year is not None:
            df = df[df["year"] == year]

        df = df.sort_values(
            ["district", "year", "month"]
        )

        records = json.loads(df.to_json(orient="records"))

        valid_scores = df["drought_risk_score"].dropna()

        return {
            "status": "success",
            "title": "Experimental Drought Risk Screening",
            "source": "Historical multi-indicator dataset",
            "method": "Experimental weighted environmental anomaly screening",
            "validated_prediction": False,
            "assessment_years": [2024, 2025],
            "filters": {
                "district": district,
                "year": year
            },
            "summary": {
                "total_records": int(len(df)),
                "valid_assessments": int(
                    df["drought_risk_score"].notna().sum()
                ),
                "insufficient_data": int(
                    df["drought_risk_score"].isna().sum()
                ),
                "average_risk_score": (
                    round(float(valid_scores.mean()), 2)
                    if not valid_scores.empty else None
                ),
                "category_distribution": {
                    str(k): int(v)
                    for k, v in df[
                        "drought_risk_category"
                    ].value_counts(dropna=False).items()
                },
                "data_quality_distribution": {
                    str(k): int(v)
                    for k, v in df[
                        "data_quality"
                    ].value_counts(dropna=False).items()
                }
            },
            "results": records
        }

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Unable to load drought risk data: {error}"
        )

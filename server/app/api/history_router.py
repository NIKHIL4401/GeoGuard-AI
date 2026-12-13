from pathlib import Path
from functools import lru_cache

import pandas as pd
from fastapi import APIRouter, HTTPException, Query


router = APIRouter(
    prefix="/api/history",
    tags=["Historical Analysis"]
)

# Project root: GeoGuard-AI/
PROJECT_ROOT = Path(__file__).resolve().parents[3]

DROUGHT_FILE = (
    PROJECT_ROOT / "ml" / "data" / "processed"
    / "drought_combined_dataset.csv"
)

FLOOD_FILE = (
    PROJECT_ROOT / "ml" / "data" / "raw"
    / "flood_historical_data.csv"
)


@lru_cache(maxsize=1)
def load_drought_data():
    if not DROUGHT_FILE.exists():
        raise HTTPException(
            status_code=500,
            detail="Drought historical dataset not found."
        )

    df = pd.read_csv(DROUGHT_FILE)

    required = {
        "district", "year", "month", "ndvi",
        "satellite_images", "data_source"
    }

    if not required.issubset(df.columns):
        raise HTTPException(
            status_code=500,
            detail="Drought dataset has an unexpected schema."
        )

    return df


@lru_cache(maxsize=1)
def load_flood_data():
    if not FLOOD_FILE.exists():
        raise HTTPException(
            status_code=500,
            detail="Flood historical dataset not found."
        )

    df = pd.read_csv(FLOOD_FILE)

    required = {
        "district", "year", "potential_water_area_sq_km",
        "satellite_images", "data_source"
    }

    if not required.issubset(df.columns):
        raise HTTPException(
            status_code=500,
            detail="Flood dataset has an unexpected schema."
        )

    return df


def filter_district(df, district):
    if not district:
        return df

    match = next(
        (
            name for name in df["district"].dropna().unique()
            if str(name).strip().lower() == district.strip().lower()
        ),
        None
    )

    if match is None:
        raise HTTPException(
            status_code=404,
            detail=f"No historical data found for district: {district}"
        )

    return df[df["district"] == match]


@router.get("/drought")
def get_drought_history(
    district: str | None = None,
    source: str = Query(
        default="satellite",
        pattern="^(satellite|synthetic|all)$"
    )
):
    """
    Monthly NDVI history.

    Default source is satellite-only.
    Synthetic records are returned only when explicitly requested.
    """

    df = load_drought_data().copy()

    if source != "all":
        df = df[df["data_source"] == source]

    df = filter_district(df, district)

    df = df.sort_values(
        ["district", "year", "month"]
    )

    records = []

    for row in df.itertuples(index=False):
        records.append({
            "district": str(row.district),
            "year": int(row.year),
            "month": int(row.month),
            "date": f"{int(row.year)}-{int(row.month):02d}",
            "ndvi": round(float(row.ndvi), 5),
            "satellite_images": int(row.satellite_images),
            "data_source": str(row.data_source)
        })

    return {
        "status": "success",
        "indicator": "NDVI",
        "unit": "NDVI index",
        "frequency": "Monthly",
        "source_filter": source,
        "observation_type": (
            "Satellite observations only"
            if source == "satellite"
            else "Synthetic records only"
            if source == "synthetic"
            else "Satellite and synthetic records, separately labelled"
        ),
        "total_records": len(records),
        "districts": sorted(df["district"].unique().tolist()),
        "records": records,
        "data_note": (
            "Satellite monthly observations are available for 7 districts. "
            "Synthetic records are not real satellite observations."
        )
    }


@router.get("/flood")
def get_flood_history(
    district: str | None = None
):
    """
    Annual potential surface-water area history.
    """

    df = load_flood_data().copy()

    df = filter_district(df, district)

    df = df.sort_values(
        ["district", "year"]
    )

    records = []

    for row in df.itertuples(index=False):
        records.append({
            "district": str(row.district),
            "year": int(row.year),
            "potential_water_area_sq_km": round(
                float(row.potential_water_area_sq_km), 3
            ),
            "satellite_images": int(row.satellite_images),
            "data_source": str(row.data_source)
        })

    return {
        "status": "success",
        "indicator": "Potential surface-water area",
        "unit": "square kilometres",
        "frequency": "Yearly",
        "total_records": len(records),
        "districts": sorted(df["district"].unique().tolist()),
        "records": records,
        "data_note": (
            "Satellite-derived potential surface-water area. "
            "This is not a confirmed flood-event record or validated "
            "flood prediction."
        )
    }


@router.get("/overview")
def get_history_overview():
    drought = load_drought_data()
    flood = load_flood_data()

    satellite_drought = drought[
        drought["data_source"] == "satellite"
    ]

    synthetic_drought = drought[
        drought["data_source"] == "synthetic"
    ]

    return {
        "status": "success",
        "region": "Rajasthan",
        "datasets": {
            "drought": {
                "total_records": len(drought),
                "satellite_records": len(satellite_drought),
                "synthetic_records": len(synthetic_drought),
                "satellite_districts": int(
                    satellite_drought["district"].nunique()
                ),
                "synthetic_districts": int(
                    synthetic_drought["district"].nunique()
                ),
                "frequency": "Monthly",
                "year_range": [
                    int(drought["year"].min()),
                    int(drought["year"].max())
                ]
            },
            "flood": {
                "total_records": len(flood),
                "districts": int(flood["district"].nunique()),
                "frequency": "Yearly",
                "year_range": [
                    int(flood["year"].min()),
                    int(flood["year"].max())
                ]
            }
        }
    }

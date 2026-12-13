import os

from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.services.ee_auth import initialize_earth_engine

from app.services.drought_service import (
    get_drought_assessment,
    get_all_drought_assessments,
    get_latest_satellite_visualization
)

from app.services.flood_service import (
    get_flood_assessment,
    get_all_flood_assessments
)

from app.db.database import SessionLocal
from app.db.drought_repository import save_drought_assessments
from app.db.flood_repository import save_flood_assessments
from app.db.models import DroughtAssessment, FloodAssessment
from app.api.weather_router import router as weather_router
from app.api.rainfall_router import router as rainfall_router
from app.api.soil_moisture_router import router as soil_moisture_router
from app.api.history_router import router as history_router
from app.api.drought_risk_router import router as drought_risk_router

from app.api.temperature_router import router as temperature_router

app = FastAPI(
    title="GeoGuard AI",
    description="Satellite-based drought and flood monitoring system for Rajasthan",
    version="1.0.0"
)

app.include_router(weather_router)
app.include_router(rainfall_router)
app.include_router(soil_moisture_router)
app.include_router(temperature_router)
app.include_router(history_router)
app.include_router(drought_risk_router)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

frontend_url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

if frontend_url:
    allowed_origins.append(frontend_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "project": "GeoGuard AI",
        "message": "Backend is running",
        "region": "Rajasthan"
    }


# --------------------------------------------------
# HEALTH
# --------------------------------------------------

@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": {
            "api": "online",
            "satellite": "Google Earth Engine configured",
            "database": "SQLite configured",
            "drought_model": "Experimental Random Forest classification",
            "flood_model": "Rule-based satellite screening"
        }
    }


# --------------------------------------------------
# RAJASTHAN DISTRICTS
# --------------------------------------------------

@app.get("/api/districts")
def get_districts():
    return {
        "region": "Rajasthan",
        "districts": [
            "Ajmer",
            "Alwar",
            "Banswara",
            "Baran",
            "Barmer",
            "Bharatpur",
            "Bhilwara",
            "Bikaner",
            "Bundi",
            "Chittaurgarh",
            "Churu",
            "Dausa",
            "Dhaulpur",
            "Dungarpur",
            "Ganganagar",
            "Hanumangarh",
            "Jaipur",
            "Jaisalmer",
            "Jalor",
            "Jhalawar",
            "Jhunjhunun",
            "Jodhpur",
            "Karauli",
            "Kota",
            "Nagaur",
            "Pali",
            "Pratapgarh",
            "Raj Samand",
            "Sawai Madhopur",
            "Sikar",
            "Sirohi",
            "Tonk",
            "Udaipur"
        ],
        "total_districts": 33
    }


# --------------------------------------------------
# INDIVIDUAL DISTRICT NDVI
# --------------------------------------------------

@app.get("/api/ndvi/{district_name}")
def get_district_ndvi(district_name: str):
    import ee

    try:
        initialize_earth_engine()

        districts = (
            ee.FeatureCollection("FAO/GAUL/2025/level2")
            .filter(ee.Filter.eq("GAUL0_NAME", "India"))
            .filter(ee.Filter.eq("GAUL1_NAME", "Rajasthan"))
            .filter(ee.Filter.eq("GAUL2_NAME", district_name))
        )

        if districts.size().getInfo() == 0:
            raise HTTPException(
                status_code=404,
                detail=f"District not found: {district_name}"
            )

        geometry = districts.geometry()

        images = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(geometry)
            .filterDate("2025-01-01", "2025-02-01")
            .filter(
                ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30)
            )
        )

        image_count = images.size().getInfo()

        if image_count == 0:
            return {
                "status": "error",
                "message": "No satellite images found"
            }

        image = images.median()

        ndvi = image.normalizedDifference(
            ["B8", "B4"]
        ).rename("NDVI")

        result = ndvi.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=geometry,
            scale=100,
            maxPixels=1e9
        ).getInfo()

        return {
            "status": "success",
            "district": district_name,
            "ndvi": result.get("NDVI"),
            "satellite_images": image_count,
            "date_range": "2025-01-01 to 2025-01-31",
            "satellite": "Sentinel-2"
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# --------------------------------------------------
# LATEST SATELLITE IMAGE AND NDVI VISUALIZATION
# --------------------------------------------------

@app.get("/api/ndvi/{district_name}/visualization")
def get_ndvi_visualization(district_name: str):
    try:
        return get_latest_satellite_visualization(district_name)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# --------------------------------------------------
# DROUGHT: ASSESS ALL DISTRICTS AND SAVE TO SQLITE
# --------------------------------------------------

@app.get("/api/drought/all")
def get_all_droughts():
    db = SessionLocal()

    try:
        response = get_all_drought_assessments()
        results = response.get("results", [])

        saved_count = save_drought_assessments(db, results)

        response["database"] = {
            "status": "saved",
            "saved_records": saved_count
        }

        return response

    except Exception as e:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        db.close()


# --------------------------------------------------
# DROUGHT: RETRIEVE SAVED RESULTS
# --------------------------------------------------

@app.get("/api/drought/results")
def get_saved_drought_results():
    db = SessionLocal()

    try:
        records = (
            db.query(DroughtAssessment)
            .order_by(DroughtAssessment.district)
            .all()
        )

        return {
            "status": "success",
            "source": "SQLite database",
            "total_districts": len(records),
            "results": [
                {
                    "district": record.district,
                    "baseline_ndvi": record.baseline_ndvi,
                    "current_ndvi": record.current_ndvi,
                    "ndvi_anomaly": record.ndvi_anomaly,
                    "anomaly_percentage": record.anomaly_percentage,
                    "assessment": record.assessment,
                    "satellite_images": record.satellite_images,
                    "historical_data": record.historical_data,
                    "satellite": record.satellite,
                    "indicator_type": record.indicator_type
                }
                for record in records
            ]
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        db.close()


# --------------------------------------------------
# DROUGHT: INDIVIDUAL DISTRICT
# --------------------------------------------------

@app.get("/api/drought/{district_name}")
def get_drought(district_name: str):
    try:
        return get_drought_assessment(district_name)

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# --------------------------------------------------
# FLOOD: ASSESS ALL DISTRICTS AND SAVE TO SQLITE
# --------------------------------------------------

@app.get("/api/flood/all")
def get_all_floods():
    db = SessionLocal()

    try:
        response = get_all_flood_assessments()
        results = response.get("results", [])

        saved_count = save_flood_assessments(db, results)

        response["database"] = {
            "status": "saved",
            "saved_records": saved_count
        }

        return response

    except Exception as e:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        db.close()


# --------------------------------------------------
# FLOOD: RETRIEVE SAVED RESULTS
# IMPORTANT: Keep this BEFORE /api/flood/{district_name}
# --------------------------------------------------

@app.get("/api/flood/results")
def get_saved_flood_results():
    db = SessionLocal()

    try:
        records = (
            db.query(FloodAssessment)
            .order_by(FloodAssessment.district)
            .all()
        )

        return {
            "status": "success",
            "source": "SQLite database",
            "total_districts": len(records),
            "results": [
                {
                    "district": record.district,
                    "date_range": {
                        "start": record.date_start,
                        "end": record.date_end
                    },
                    "potential_water_area_sq_km": record.potential_water_area_sq_km,
                    "historical_baseline_sq_km": record.historical_baseline_sq_km,
                    "water_area_anomaly_sq_km": record.water_area_anomaly_sq_km,
                    "water_area_anomaly_percentage": record.water_area_anomaly_percentage,
                    "water_status": record.water_status,
                    "historical_data": record.historical_data,
                    "satellite_images": record.satellite_images,
                    "satellite": record.satellite,
                    "method": record.method,
                    "threshold_db": record.threshold_db,
                    "indicator_type": record.indicator_type
                }
                for record in records
            ]
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        db.close()


# --------------------------------------------------
# FLOOD: INDIVIDUAL DISTRICT
# IMPORTANT: Keep this AFTER /api/flood/results
# --------------------------------------------------

@app.get("/api/flood/{district_name}")
def get_flood(district_name: str):
    try:
        return get_flood_assessment(district_name)

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

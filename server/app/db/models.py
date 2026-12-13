
from sqlalchemy import Column, Integer, Float, String, DateTime, JSON
from sqlalchemy.sql import func

from app.db.database import Base


class DroughtAssessment(Base):
    __tablename__ = "drought_assessments"

    id = Column(Integer, primary_key=True, index=True)

    district = Column(String, unique=True, nullable=False, index=True)

    baseline_ndvi = Column(Float, nullable=True)
    current_ndvi = Column(Float, nullable=True)

    ndvi_anomaly = Column(Float, nullable=True)
    anomaly_percentage = Column(Float, nullable=True)

    assessment = Column(String, nullable=False)

    satellite_images = Column(Integer, default=0)

    historical_data = Column(JSON, nullable=True)

    satellite = Column(String, default="Sentinel-2")

    indicator_type = Column(
        String,
        default="Rule-based vegetation stress indicator"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class FloodAssessment(Base):
    __tablename__ = "flood_assessments"

    id = Column(Integer, primary_key=True, index=True)

    district = Column(String, unique=True, nullable=False, index=True)

    date_start = Column(String, nullable=True)
    date_end = Column(String, nullable=True)

    potential_water_area_sq_km = Column(Float, nullable=True)
    historical_baseline_sq_km = Column(Float, nullable=True)

    water_area_anomaly_sq_km = Column(Float, nullable=True)
    water_area_anomaly_percentage = Column(Float, nullable=True)

    water_status = Column(String, nullable=False)

    historical_data = Column(JSON, nullable=True)

    satellite_images = Column(Integer, default=0)

    satellite = Column(String, default="Sentinel-1 SAR")

    method = Column(String, nullable=True)
    threshold_db = Column(Float, nullable=True)

    indicator_type = Column(
        String,
        default="Historical potential surface-water anomaly screening"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

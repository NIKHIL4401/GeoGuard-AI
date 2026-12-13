
from sqlalchemy.orm import Session

from app.db.models import DroughtAssessment


def save_drought_assessments(db: Session, results: list):
    saved_count = 0

    for item in results:
        district_name = item["district"]

        record = (
            db.query(DroughtAssessment)
            .filter(DroughtAssessment.district == district_name)
            .first()
        )

        if record is None:
            record = DroughtAssessment(district=district_name)
            db.add(record)

        record.baseline_ndvi = item.get("historical_baseline")
        record.current_ndvi = item.get("current_ndvi")
        record.ndvi_anomaly = item.get("ndvi_anomaly")
        record.anomaly_percentage = item.get("anomaly_percentage")
        record.assessment = item.get("assessment", "Unknown")
        record.satellite_images = item.get("satellite_images", 0)
        record.historical_data = item.get("historical_data")
        record.satellite = item.get("satellite", "Sentinel-2")
        record.indicator_type = item.get(
            "indicator_type",
            "Rule-based vegetation stress indicator"
        )

        saved_count += 1

    try:
        db.commit()
        return saved_count
    except Exception:
        db.rollback()
        raise

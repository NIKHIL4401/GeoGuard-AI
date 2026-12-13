
from app.db.models import FloodAssessment


def save_flood_assessments(db, results):
    saved_count = 0

    for item in results:
        if item.get("status") != "success":
            continue

        district = item["district"]

        record = (
            db.query(FloodAssessment)
            .filter(FloodAssessment.district == district)
            .first()
        )

        if record is None:
            record = FloodAssessment(district=district)
            db.add(record)

        date_range = item.get("date_range") or {}

        record.date_start = date_range.get("start")
        record.date_end = date_range.get("end")

        record.potential_water_area_sq_km = item.get(
            "potential_water_area_sq_km"
        )
        record.historical_baseline_sq_km = item.get(
            "historical_baseline_sq_km"
        )

        record.water_area_anomaly_sq_km = item.get(
            "water_area_anomaly_sq_km"
        )
        record.water_area_anomaly_percentage = item.get(
            "water_area_anomaly_percentage"
        )

        record.water_status = item.get(
            "water_status",
            "Unknown"
        )

        record.historical_data = item.get("historical_data")
        record.satellite_images = item.get("satellite_images", 0)
        record.satellite = item.get("satellite", "Sentinel-1 SAR")
        record.method = item.get("method")
        record.threshold_db = item.get("threshold_db")
        record.indicator_type = item.get("indicator_type")

        saved_count += 1

    db.commit()

    return saved_count

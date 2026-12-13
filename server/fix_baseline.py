
from app.db.database import SessionLocal
from app.db.models import DroughtAssessment

db = SessionLocal()

try:
    records = db.query(DroughtAssessment).all()
    updated = 0
    skipped = []

    for record in records:
        history = record.historical_data or []

        valid_values = [
            item["ndvi"]
            for item in history
            if item.get("ndvi") is not None
            and 2021 <= item.get("year", 0) <= 2024
        ]

        if len(valid_values) < 3:
            skipped.append(record.district)
            continue

        record.baseline_ndvi = round(
            sum(valid_values) / len(valid_values), 4
        )
        updated += 1

    db.commit()

    print(f"Updated records: {updated}")
    print(f"Skipped districts: {skipped}")

except Exception:
    db.rollback()
    raise

finally:
    db.close()

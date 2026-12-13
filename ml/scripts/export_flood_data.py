
import sqlite3
import pandas as pd
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]

DB_FILE = PROJECT_DIR / "server" / "geoguard.db"
OUTPUT_DIR = PROJECT_DIR / "ml" / "data" / "raw"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "flood_training_data.csv"

conn = sqlite3.connect(DB_FILE)

df = pd.read_sql_query(
    "SELECT * FROM flood_assessments",
    conn
)

conn.close()

# Expand historical observations into a separate CSV
historical_records = []

for _, row in df.iterrows():
    history = json.loads(row["historical_data"] or "[]")

    for item in history:
        historical_records.append({
            "district": row["district"],
            "year": item["year"],
            "potential_water_area_sq_km":
                item["potential_water_area_sq_km"],
            "satellite_images": item["satellite_images"],
            "data_source": "satellite_historical"
        })

historical_df = pd.DataFrame(historical_records)

historical_file = OUTPUT_DIR / "flood_historical_data.csv"
historical_df.to_csv(historical_file, index=False)

df.to_csv(OUTPUT_FILE, index=False)

print("Flood export completed.")
print("Current district records:", len(df))
print("Historical observations:", len(historical_df))
print("Districts:", df["district"].nunique())
print("Current CSV:", OUTPUT_FILE)
print("Historical CSV:", historical_file)


import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
FILE = BASE_DIR / "data" / "raw" / "flood_historical_data.csv"

df = pd.read_csv(FILE)

print("TOTAL RECORDS:", len(df))
print("DISTRICTS:", df["district"].nunique())

print("\nOBSERVATIONS PER YEAR:")
print(df.groupby("year").size())

print("\nWATER AREA STATISTICS:")
print(df["potential_water_area_sq_km"].describe())

print("\nMISSING VALUES:")
print(df.isnull().sum())

print("\nSAMPLE:")
print(df.head(10).to_string(index=False))

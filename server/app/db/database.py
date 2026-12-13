import os
import shutil
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parents[2]
LOCAL_DATABASE_PATH = BASE_DIR / "geoguard.db"

configured_path = os.getenv("GEOGUARD_DB_PATH")

if configured_path:
    DATABASE_PATH = Path(configured_path).resolve()
else:
    DATABASE_PATH = LOCAL_DATABASE_PATH.resolve()

DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

# Copy the existing database only if persistent storage is empty.
if (
    configured_path
    and DATABASE_PATH != LOCAL_DATABASE_PATH.resolve()
    and not DATABASE_PATH.exists()
    and LOCAL_DATABASE_PATH.exists()
):
    shutil.copy2(LOCAL_DATABASE_PATH, DATABASE_PATH)
    print(f"Existing GeoGuard database copied to {DATABASE_PATH}")

DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
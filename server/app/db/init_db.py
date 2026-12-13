
from app.db.database import Base, engine
from app.db.models import DroughtAssessment, FloodAssessment


def initialize_database():
    Base.metadata.create_all(bind=engine)
    print("GeoGuard AI SQLite database initialized successfully.")
    print("Drought and flood tables are ready.")


if __name__ == "__main__":
    initialize_database()

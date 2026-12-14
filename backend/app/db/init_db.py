
from app.db.database import Base, engine

# Import models before creating tables
from app.db.models.document import Document, ProcessingHistory


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")


if __name__ == "__main__":
    create_tables()

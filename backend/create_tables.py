from database import init_db, engine
from models import * # Ensure all models are imported so they are registered in Base.metadata

if __name__ == "__main__":
    print("Initializing database tables...")
    init_db()
    print("Tables initialized successfully.")

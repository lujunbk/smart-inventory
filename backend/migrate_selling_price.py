
from sqlalchemy import create_engine, text
from config import get_settings

settings = get_settings()
engine = create_engine(settings.database_url)

with engine.connect() as conn:
    try:
        # SQLite doesn't support AFTER clause
        conn.execute(text("ALTER TABLE products ADD COLUMN selling_price DECIMAL(10,2)"))
        conn.commit()
        print("Successfully added selling_price column to products table.")
    except Exception as e:
        print(f"Error: {e}")

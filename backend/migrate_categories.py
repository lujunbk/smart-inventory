from database import SessionLocal
from sqlalchemy import text
import sys

def migrate():
    db = SessionLocal()
    try:
        print("Adding store_id column to categories table...")
        try:
            db.execute(text("ALTER TABLE categories ADD COLUMN store_id INTEGER REFERENCES stores(id)"))
            db.commit()
            print("Column added.")
        except Exception as e:
            if "duplicate column name" in str(e).lower() or "already exists" in str(e).lower():
                print("Column already exists.")
            else:
                print(f"Error adding column: {e}")
                return

        print("Setting default store_id = 1 for existing categories...")
        db.execute(text("UPDATE categories SET store_id = 1 WHERE store_id IS NULL"))
        db.commit()
        print("Updated.")

        print("Adding unique constraint...")
        try:
            # SQLite doesn't support adding constraints via ALTER TABLE directly in all versions 
            # or requires a specific syntax. For simplicity, and since it's SQLite, 
            # we can try ADD CONSTRAINT or just leave it if it fails as the app will handle it.
            # However, for SQLite, usually you have to RECREATE the table to add constraints.
            # Let's try to add a unique index instead if ALTER TABLE fails.
            db.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS _category_name_store_idx ON categories (name, store_id)"))
            db.commit()
            print("Unique index created.")
        except Exception as e:
            print(f"Note: Could not add unique index/constraint: {e}")

        print("Migration completed successfully.")
    except Exception as e:
        print(f"Migration failed: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    migrate()

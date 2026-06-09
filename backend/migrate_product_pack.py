from database import SessionLocal
from sqlalchemy import text

def migrate():
    db = SessionLocal()
    try:
        print("Adding pack_code and pack_price columns to products table...")
        
        # Add pack_code
        try:
            db.execute(text("ALTER TABLE products ADD COLUMN pack_code VARCHAR(50)"))
            db.commit()
            print("pack_code column added.")
        except Exception as e:
            if "duplicate column name" in str(e).lower() or "already exists" in str(e).lower():
                print("pack_code column already exists.")
            else:
                print(f"Error adding pack_code: {e}")

        # Add pack_price
        try:
            db.execute(text("ALTER TABLE products ADD COLUMN pack_price NUMERIC(10, 2)"))
            db.commit()
            print("pack_price column added.")
        except Exception as e:
            if "duplicate column name" in str(e).lower() or "already exists" in str(e).lower():
                print("pack_price column already exists.")
            else:
                print(f"Error adding pack_price: {e}")

        print("Migration completed.")
    except Exception as e:
        print(f"Migration failed: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    migrate()

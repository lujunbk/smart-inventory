
import sqlite3

db_path = 'smart_inventory.db'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    print("Dropping old unique index ix_products_code...")
    cursor.execute("DROP INDEX IF EXISTS ix_products_code")
    
    print("Creating new composite unique index ix_products_code_store...")
    # This index allows the same code for different stores
    cursor.execute("CREATE UNIQUE INDEX ix_products_code_store ON products (code, store_id)")
    
    # Also add an index on store_id for performance
    cursor.execute("CREATE INDEX IF NOT EXISTS ix_products_store_id ON products (store_id)")
    
    conn.commit()
    print("Database schema updated successfully.")
    
except Exception as e:
    conn.rollback()
    print(f"Error updating schema: {e}")
finally:
    conn.close()

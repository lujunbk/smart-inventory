import sqlite3
import os

db_path = 'smart_inventory.db'
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, status FROM products WHERE status IS NULL;")
    rows = cursor.fetchall()
    if rows:
        print(f"Found {len(rows)} products with NULL status:")
        for r in rows:
            print(r)
    else:
        print("No products with NULL status found.")
    conn.close()

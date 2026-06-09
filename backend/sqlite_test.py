import sqlite3

try:
    conn = sqlite3.connect('smart_inventory.db', timeout=5)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print(f"Tables: {tables}")
    conn.close()
    print("SQLite connection successful")
except Exception as e:
    print(f"SQLite connection failed: {e}")

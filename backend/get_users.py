import sqlite3
conn = sqlite3.connect('smart_inventory.db')
cursor = conn.cursor()
cursor.execute("SELECT id, username, role FROM users;")
print(cursor.fetchall())
conn.close()

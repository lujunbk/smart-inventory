import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='root',
        password='123456',
        database='smart_inventory',
        port=3306,
        connect_timeout=5
    )
    print("MySQL connection successful")
    with conn.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM products")
        print(f"Products: {cursor.fetchone()[0]}")
        cursor.execute("SELECT COUNT(*) FROM purchases")
        print(f"Purchases: {cursor.fetchone()[0]}")
        cursor.execute("SELECT COUNT(*) FROM recycles")
        print(f"Recycles: {cursor.fetchone()[0]}")
    conn.close()
except Exception as e:
    print(f"MySQL connection failed: {e}")

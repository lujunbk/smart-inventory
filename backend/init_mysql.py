import pymysql
from config import get_settings
import sys

def create_database():
    settings = get_settings()
    # Parse connection string to get host, user, password, etc.
    # Expected format: mysql+pymysql://root:123456@localhost:3306/smart_inventory
    
    db_url = settings.database_url
    if not db_url.startswith("mysql"):
        print("DATABASE_URL is not a MySQL connection string.")
        return

    try:
        # Extract parts manually for simplicity
        # mysql+pymysql://user:password@host:port/dbname
        parts = db_url.split("://")[1]
        auth, rest = parts.split("@")
        user, password = auth.split(":")
        host_port, db_name = rest.split("/")
        if ":" in host_port:
            host, port = host_port.split(":")
            port = int(port)
        else:
            host = host_port
            port = 3306

        print(f"Connecting to MySQL at {host}:{port} as {user}...")
        
        # Connect without database name to create it
        conn = pymysql.connect(
            host=host,
            user=user,
            password=password,
            port=port
        )
        
        with conn.cursor() as cursor:
            print(f"Creating database '{db_name}' if not exists...")
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        
        conn.close()
        print("Database creation/verification successful.")
        
    except Exception as e:
        print(f"Error creating database: {e}")
        sys.exit(1)

if __name__ == "__main__":
    create_database()

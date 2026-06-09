from database import engine
from sqlalchemy import text

def check_tables():
    with engine.connect() as conn:
        for table in ['products', 'categories']:
            print(f"\nTable info for: {table}")
            try:
                res = conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
                for r in res:
                    print(r)
            except Exception as e:
                print(f"Error checking {table}: {e}")

if __name__ == "__main__":
    check_tables()

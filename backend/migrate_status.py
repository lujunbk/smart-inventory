from database import engine
from sqlalchemy import inspect, text

inspector = inspect(engine)
columns = inspector.get_columns('purchases')
column_names = [c['name'] for c in columns]
print(f"Columns in 'purchases': {column_names}")

if 'status' not in column_names:
    print("Column 'status' is missing. Attempting to add it...")
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE purchases ADD COLUMN status VARCHAR(20) DEFAULT 'completed'"))
        # 同时为现有数据更新状态（如果是空的话）
        conn.execute(text("UPDATE purchases SET status = 'completed' WHERE status IS NULL"))
        print("Column 'status' added successfully.")
else:
    print("Column 'status' already exists.")


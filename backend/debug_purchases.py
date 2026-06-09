from database import engine
from sqlalchemy import text

with engine.connect() as conn:
    result = conn.execute(text("SELECT status, count(*) FROM purchases GROUP BY status"))
    for row in result:
        print(f"Status: {row[0]}, Count: {row[1]}")

    result = conn.execute(text("SELECT id, order_id, product_id, status FROM purchases LIMIT 10"))
    for row in result:
        print(row)

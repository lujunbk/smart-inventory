from database import SessionLocal
from api.purchases import get_purchase_orders
import traceback

class MockUser:
    username = "admin"

with open("sim_log.txt", "w", encoding="utf-8") as f:
    f.write("Starting simulation...\n")
    db = SessionLocal()
    try:
        res = get_purchase_orders(db=db, current_user=MockUser(), status="completed")
        f.write(f"SUCCESS: Found {res['total']} orders.\n")
        f.write(f"First 2 items: {res['items'][:2]}\n")
    except Exception as e:
        f.write(f"FAILED: {type(e).__name__}: {str(e)}\n")
        f.write(traceback.format_exc())
    finally:
        db.close()
    f.write("Done.\n")

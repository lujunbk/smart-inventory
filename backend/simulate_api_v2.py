from database import SessionLocal
from api.purchases import get_purchase_orders
import sys

class MockUser:
    username = "admin"

db = SessionLocal()
try:
    print("Testing get_purchase_orders...")
    res = get_purchase_orders(db=db, current_user=MockUser(), status="completed")
    print(f"Success! Found {res['total']} orders.")
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
finally:
    db.close()

from database import SessionLocal
from api.purchases import get_purchase_orders
import traceback

class MockUser:
    username = "admin"

with open("sim_log_v4.txt", "w", encoding="utf-8") as f:
    f.write("Starting simulation V4...\n")
    db = SessionLocal()
    try:
        # Provide explicit defaults to avoid Query objects
        res = get_purchase_orders(
            db=db, 
            current_user=MockUser(), 
            status="completed",
            page=1,
            page_size=20,
            product_id=None,
            start_date=None,
            end_date=None
        )
        f.write(f"SUCCESS: Found {res['total']} orders.\n")
        f.write(f"First item: {res['items'][0] if res['items'] else 'None'}\n")
    except Exception as e:
        f.write(f"FAILED: {type(e).__name__}: {str(e)}\n")
        f.write(traceback.format_exc())
    finally:
        db.close()
    f.write("Done.\n")

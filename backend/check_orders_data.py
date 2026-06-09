import sys
import os
import traceback
sys.path.append(os.getcwd())

from database import SessionLocal
from api.purchases import get_purchase_orders

def check_all_orders():
    db = SessionLocal()
    try:
        print("Checking completed orders...")
        res = get_purchase_orders(page=1, page_size=100, status="completed", db=db, current_user=None)
        print(f"Total completed: {res['total']}")
        
        print("Checking pending orders...")
        res = get_purchase_orders(page=1, page_size=100, status="pending", db=db, current_user=None)
        print(f"Total pending: {res['total']}")
        
        print("Check completed.")
    except Exception as e:
        print(f"Error checking orders: {e}")
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    check_all_orders()

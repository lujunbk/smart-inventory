import sys
import os
import traceback
sys.path.append(os.getcwd())

from database import SessionLocal
from services.inventory import InventoryService

def check_overview():
    db = SessionLocal()
    try:
        print("Checking Inventory Overview...")
        ov = InventoryService.get_inventory_overview(db)
        print(f"Overview: {ov}")
    except Exception as e:
        print(f"Error in Overview: {e}")
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    check_overview()

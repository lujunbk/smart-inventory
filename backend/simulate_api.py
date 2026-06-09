from database import SessionLocal
from api.purchases import get_purchase_orders
from pydantic import BaseModel

# Mock user
class MockUser:
    username = "admin"

db = SessionLocal()
try:
    # Simulate API call parameters
    params = {
        "page": 1,
        "page_size": 20,
        "status": "completed",
        "db": db,
        "current_user": MockUser()
    }
    
    result = get_purchase_orders(**params)
    print(f"Total found: {result['total']}")
    print(f"Items count: {len(result['items'])}")
    if result['items']:
        print(f"First item: {result['items'][0]}")
        
except Exception as e:
    import traceback
    print(f"Error: {e}")
    traceback.print_exc()
finally:
    db.close()

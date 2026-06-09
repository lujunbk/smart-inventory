from database import SessionLocal
from models.product import Product

db = SessionLocal()
try:
    count = db.query(Product).count()
    print(f"Product count: {count}")
finally:
    db.close()

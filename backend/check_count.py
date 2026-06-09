from database import SessionLocal
from models.inventory import Recycle

db = SessionLocal()
try:
    count = db.query(Recycle).count()
    print(f"Recycle records: {count}")
finally:
    db.close()

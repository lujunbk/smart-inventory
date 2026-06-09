
from database import SessionLocal
from models.product import Product
from models.price import PriceRecord, PricePrediction
from models.inventory import Purchase, Recycle, InventoryAdjustment

def migrate_to_store1():
    db = SessionLocal()
    tables = [Product, PriceRecord, PricePrediction, Purchase, Recycle, InventoryAdjustment]
    
    for model in tables:
        count = db.query(model).filter(model.store_id == None).update({model.store_id: 1})
        print(f"Migrated {count} records in {model.__tablename__} to store_id=1")
    
    db.commit()
    print("Migration committed.")

if __name__ == "__main__":
    migrate_to_store1()

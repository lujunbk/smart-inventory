
from database import SessionLocal
from models.product import Product
from models.price import PriceRecord, PricePrediction
from models.inventory import Purchase, Recycle, InventoryAdjustment

def sync_data_1_to_2():
    db = SessionLocal()
    # Tables to sync
    tables = [Product, PriceRecord, PricePrediction, Purchase, Recycle, InventoryAdjustment]
    
    # Clear Store 2 first to avoid conflicts and start clean
    for model in tables:
        db.query(model).filter(model.store_id == 2).delete()
    db.commit()
    print("Cleared Store 2 data.")

    # Copy from Store 1 to Store 2
    for model in tables:
        items = db.query(model).filter(model.store_id == 1).all()
        new_items = []
        for item in items:
            # Get all column names except id and store_id
            attrs = {c.name: getattr(item, c.name) for c in item.__table__.columns if c.name not in ['id', 'store_id']}
            attrs['store_id'] = 2
            new_items.append(model(**attrs))
        
        db.add_all(new_items)
        db.commit() # Commit each table to see progress
        print(f"Synced {len(new_items)} records into {model.__tablename__} for Store 2")

if __name__ == "__main__":
    sync_data_1_to_2()

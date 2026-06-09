
from database import SessionLocal
from models.product import Product
from models.price import PriceRecord, PricePrediction
from models.inventory import Purchase, Recycle, InventoryAdjustment
from sqlalchemy import func

def check_nulls():
    db = SessionLocal()
    tables = [Product, PriceRecord, PricePrediction, Purchase, Recycle, InventoryAdjustment]
    
    for model in tables:
        count = db.query(model).filter(model.store_id == None).count()
        print(f"{model.__tablename__} null store_id: {count}")
        
    # Check distinct store_ids
    for model in tables:
        stores = db.query(model.store_id, func.count('*')).group_by(model.store_id).all()
        print(f"{model.__tablename__} store_id distribution: {stores}")

if __name__ == "__main__":
    check_nulls()

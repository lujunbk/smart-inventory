
from database import SessionLocal
from models.product import Product, Category
from models.price import PriceRecord, PricePrediction
from models.inventory import Purchase, Recycle, InventoryAdjustment
from models.store import Store, store_managers
from models.user import User
from sqlalchemy import insert

def full_sync_1_to_2():
    db = SessionLocal()
    
    # 1. Grant all users access to all stores
    users = db.query(User).all()
    stores = db.query(Store).all()
    for u in users:
        for s in stores:
            # Check if exists
            exists = db.query(store_managers).filter_by(user_id=u.id, store_id=s.id).first()
            if not exists:
                db.execute(insert(store_managers).values(user_id=u.id, store_id=s.id))
    db.commit()
    print("Granted all users access to all stores.")

    # 2. Sync Products and related data from 1 to 2
    # Clear Store 2 first
    db.query(PricePrediction).filter(PricePrediction.store_id == 2).delete()
    db.query(PriceRecord).filter(PriceRecord.store_id == 2).delete()
    db.query(Purchase).filter(Purchase.store_id == 2).delete()
    db.query(Recycle).filter(Recycle.store_id == 2).delete()
    db.query(InventoryAdjustment).filter(InventoryAdjustment.store_id == 2).delete()
    db.query(Product).filter(Product.store_id == 2).delete()
    db.commit()
    print("Cleared Store 2 records.")

    # Get all products from Store 1
    p1_list = db.query(Product).filter(Product.store_id == 1).all()
    code_to_new_id = {}
    
    # Copy products
    for p in p1_list:
        attrs = {c.name: getattr(p, c.name) for c in p.__table__.columns if c.name not in ['id', 'store_id']}
        attrs['store_id'] = 2
        new_p = Product(**attrs)
        db.add(new_p)
        db.flush() # Get new_p.id
        code_to_new_id[p.code] = new_p.id
    
    db.commit()
    print(f"Copied {len(p1_list)} products to Store 2.")

    # Helper to sync related tables
    def sync_table(model, old_store_id, new_store_id):
        old_items = db.query(model).filter(model.store_id == old_store_id).all()
        new_items = []
        for item in old_items:
            # Find the corresponding product in the new store
            # Need to get the product code from the old item
            old_p = db.query(Product).filter(Product.id == item.product_id).first()
            if not old_p or old_p.code not in code_to_new_id:
                continue
            
            attrs = {c.name: getattr(item, c.name) for c in item.__table__.columns if c.name not in ['id', 'store_id', 'product_id']}
            attrs['store_id'] = new_store_id
            attrs['product_id'] = code_to_new_id[old_p.code]
            new_items.append(model(**attrs))
        
        db.add_all(new_items)
        db.commit()
        print(f"Synced {len(new_items)} records for {model.__tablename__}")

    sync_table(PriceRecord, 1, 2)
    sync_table(PricePrediction, 1, 2)
    sync_table(Purchase, 1, 2)
    sync_table(Recycle, 1, 2)
    sync_table(InventoryAdjustment, 1, 2)

if __name__ == "__main__":
    full_sync_1_to_2()


from database import SessionLocal
from models.product import Product, Category
from models.price import PriceRecord, PricePrediction
from models.inventory import Purchase, Recycle, InventoryAdjustment
from models.store import Store, store_managers
from models.user import User
from sqlalchemy import insert
import traceback

def full_sync_1_to_2():
    db = SessionLocal()
    
    try:
        # 1. Grant all users access to all stores
        print("Granting access...")
        users = db.query(User).all()
        stores = db.query(Store).all()
        for u in users:
            for s in stores:
                exists = db.query(store_managers).filter_by(user_id=u.id, store_id=s.id).first()
                if not exists:
                    db.execute(insert(store_managers).values(user_id=u.id, store_id=s.id))
        db.commit()
    except Exception:
        print("Access grant failed (maybe already exists)")
        db.rollback()

    try:
        # 2. Sync Products and related data from 1 to 2
        print("Clearing Store 2...")
        db.query(PricePrediction).filter(PricePrediction.store_id == 2).delete()
        db.query(PriceRecord).filter(PriceRecord.store_id == 2).delete()
        db.query(Purchase).filter(Purchase.store_id == 2).delete()
        db.query(Recycle).filter(Recycle.store_id == 2).delete()
        db.query(InventoryAdjustment).filter(InventoryAdjustment.store_id == 2).delete()
        db.query(Product).filter(Product.store_id == 2).delete()
        db.commit()
    except Exception as e:
        print(f"Clear failed: {e}")
        db.rollback()

    print("Copying products...")
    p1_list = db.query(Product).filter(Product.store_id == 1).all()
    code_to_new_id = {}
    
    for p in p1_list:
        try:
            attrs = {c.name: getattr(p, c.name) for c in p.__table__.columns if c.name not in ['id', 'store_id']}
            attrs['store_id'] = 2
            new_p = Product(**attrs)
            db.add(new_p)
            db.flush()
            code_to_new_id[p.code] = new_p.id
        except Exception as e:
            print(f"Product {p.code} copy failed: {e}")
            db.rollback()
    
    db.commit()
    print(f"Copied {len(code_to_new_id)} products.")

    def sync_table(model, name):
        print(f"Syncing {name}...")
        old_items = db.query(model).filter(model.store_id == 1).all()
        count = 0
        for item in old_items:
            try:
                old_p = db.query(Product).filter(Product.id == item.product_id).first()
                if not old_p or old_p.code not in code_to_new_id:
                    continue
                
                attrs = {c.name: getattr(item, c.name) for c in item.__table__.columns if c.name not in ['id', 'store_id', 'product_id']}
                attrs['store_id'] = 2
                attrs['product_id'] = code_to_new_id[old_p.code]
                db.add(model(**attrs))
                count += 1
                if count % 50 == 0:
                    db.flush()
            except Exception as e:
                print(f"Error in {name}: {e}")
                db.rollback()
        
        db.commit()
        print(f"Synced {count} {name}")

    sync_table(PriceRecord, "PriceRecord")
    sync_table(PricePrediction, "PricePrediction")
    sync_table(Purchase, "Purchase")
    sync_table(Recycle, "Recycle")
    sync_table(InventoryAdjustment, "InventoryAdjustment")

if __name__ == "__main__":
    full_sync_1_to_2()


from database import SessionLocal
from models.product import Product
from models.price import PriceRecord, PricePrediction
from models.inventory import Purchase, Recycle, InventoryAdjustment

def duplicate_to_store1():
    db = SessionLocal()
    # First, clear Store 1 to avoid conflicts
    db.query(Product).filter(Product.store_id == 1).delete()
    db.query(PriceRecord).filter(PriceRecord.store_id == 1).delete()
    db.query(PricePrediction).filter(PricePrediction.store_id == 1).delete()
    db.query(Purchase).filter(Purchase.store_id == 1).delete()
    db.query(Recycle).filter(Recycle.store_id == 1).delete()
    db.query(InventoryAdjustment).filter(InventoryAdjustment.store_id == 1).delete()
    db.commit()

    # Now copy from 2 to 1
    # Note: Copying objects in SQLAlchemy is slightly tricky, we need to make them new.
    def copy_model(model, from_id, to_id):
        items = db.query(model).filter(model.store_id == from_id).all()
        new_items = []
        for item in items:
            # Create a dict of attributes, removing internal ones
            d = {c.name: getattr(item, c.name) for c in item.__table__.columns if c.name not in ['id', 'store_id']}
            d['store_id'] = to_id
            new_items.append(model(**d))
        db.add_all(new_items)
        return len(new_items)

    p_count = copy_model(Product, 2, 1)
    pr_count = copy_model(PriceRecord, 2, 1)
    pp_count = copy_model(PricePrediction, 2, 1)
    pur_count = copy_model(Purchase, 2, 1)
    rec_count = copy_model(Recycle, 2, 1)
    adj_count = copy_model(InventoryAdjustment, 2, 1)
    
    db.commit()
    print(f"Duplicated data to Store 1: {p_count} products, {pr_count} records, {pp_count} predictions, {pur_count} purchases.")

if __name__ == "__main__":
    duplicate_to_store1()

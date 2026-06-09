
from database import SessionLocal
from models.inventory import Purchase
from models.price import PriceRecord
from sqlalchemy import func
from sqlalchemy.orm import aliased

def debug_sum():
    db = SessionLocal()
    store_ids = [2]
    
    # Check purchases
    p_count = db.query(Purchase).filter(Purchase.store_id.in_(store_ids), Purchase.remaining_quantity > 0).count()
    print(f"Purchases with stock in S2: {p_count}")
    
    # Check price records
    pr_count = db.query(PriceRecord).filter(PriceRecord.store_id.in_(store_ids)).count()
    print(f"PriceRecords in S2: {pr_count}")
    
    # Check join
    latest_price_id_sub = db.query(
        PriceRecord.product_id,
        func.max(PriceRecord.id).label("max_id")
    ).filter(PriceRecord.store_id.in_(store_ids)).group_by(PriceRecord.product_id).subquery()
    
    latest_prices_sub = db.query(
        PriceRecord.product_id,
        PriceRecord.price
    ).join(
        latest_price_id_sub,
        PriceRecord.id == latest_price_id_sub.c.max_id
    ).subquery()
    
    p_val_alias = aliased(Purchase)
    matches = db.query(
        p_val_alias.product_id,
        p_val_alias.remaining_quantity,
        latest_prices_sub.c.price
    ).join(
        latest_prices_sub,
        p_val_alias.product_id == latest_prices_sub.c.product_id
    ).filter(
        p_val_alias.remaining_quantity > 0,
        p_val_alias.store_id.in_(store_ids)
    ).all()
    
    print(f"Matched items: {len(matches)}")
    if matches:
        print(f"Sample match: {matches[0]}")
    
    total = sum(m[1] * m[2] for m in matches)
    print(f"Calculated Total: {total}")

if __name__ == "__main__":
    debug_sum()

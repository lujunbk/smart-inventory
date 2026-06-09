
from database import SessionLocal
from services.inventory import InventoryService
from sqlalchemy import func
import json

def debug_overview_sql():
    db = SessionLocal()
    store_ids = [2]
    
    # 5. 总当前市值
    from models.price import PriceRecord
    from models.inventory import Purchase
    from sqlalchemy.orm import aliased
    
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
    pred_val_query = db.query(
        func.sum(p_val_alias.remaining_quantity * latest_prices_sub.c.price)
    ).join(
        latest_prices_sub,
        p_val_alias.product_id == latest_prices_sub.c.product_id
    ).filter(
        p_val_alias.remaining_quantity > 0
    )
    if store_ids is not None:
        pred_val_query = pred_val_query.filter(p_val_alias.store_id.in_(store_ids))
    
    print(f"SQL: {pred_val_query}")
    print(f"Result: {pred_val_query.scalar()}")

if __name__ == "__main__":
    debug_overview_sql()

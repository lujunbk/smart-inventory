
from database import SessionLocal
from services.inventory import InventoryService
from models.inventory import Purchase
from models.price import PricePrediction
from sqlalchemy import func
from sqlalchemy.orm import aliased

def debug_ai_sum():
    db = SessionLocal()
    store_ids = [2]
    
    p_alias = aliased(Purchase)
    pred_alias = aliased(PricePrediction)
    
    ai_pred_val_query = db.query(
        func.sum(p_alias.remaining_quantity * pred_alias.predicted_price)
    ).join(
        pred_alias,
        (p_alias.product_id == pred_alias.product_id) & (p_alias.store_id == pred_alias.store_id)
    ).filter(
        p_alias.remaining_quantity > 0,
        p_alias.store_id.in_(store_ids)
    )
    
    print(f"AI SQL: {ai_pred_val_query}")
    print(f"AI Result: {ai_pred_val_query.scalar()}")

if __name__ == "__main__":
    debug_ai_sum()

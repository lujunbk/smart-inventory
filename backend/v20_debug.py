import sys
import os
import traceback

sys.path.append(os.getcwd())

from database import SessionLocal
from services.inventory import InventoryService

def main():
    db = SessionLocal()
    try:
        print("START")
        from models.inventory import Purchase, Recycle
        from models.price import PriceRecord
        from sqlalchemy import func
        from datetime import datetime, timedelta
        
        print("SKU COUNT...")
        sku_count = db.query(func.count(func.distinct(Purchase.product_id))).filter(Purchase.remaining_quantity > 0).scalar() or 0
        print(f"SKU: {sku_count}")

        print("TOTAL QTY...")
        total_quantity = db.query(func.sum(Purchase.remaining_quantity)).filter(Purchase.remaining_quantity > 0).scalar() or 0
        print(f"QTY: {total_quantity}")

        print("PROFIT...")
        thirty_days_ago = datetime.now() - timedelta(days=30)
        total_profit_30d = db.query(func.sum(Recycle.actual_profit)).filter(Recycle.recycle_date >= thirty_days_ago).scalar() or 0
        print(f"PROFIT: {total_profit_30d}")

        print("STOCK VALUE...")
        total_stock_value = db.query(func.sum(Purchase.remaining_quantity * Purchase.purchase_price)).filter(Purchase.remaining_quantity > 0).scalar() or 0
        print(f"VALUE: {total_stock_value}")

        print("PREDICTED VALUE SUBQUERIES...")
        latest_price_id_sub = db.query(PriceRecord.product_id, func.max(PriceRecord.id).label("max_id")).group_by(PriceRecord.product_id).subquery()
        latest_prices_sub = db.query(PriceRecord.product_id, PriceRecord.price).join(latest_price_id_sub, PriceRecord.id == latest_price_id_sub.c.max_id).subquery()
        
        print("PREDICTED VALUE SUM...")
        total_predicted_value = db.query(func.sum(Purchase.remaining_quantity * latest_prices_sub.c.price)).join(latest_prices_sub, Purchase.product_id == latest_prices_sub.c.product_id).filter(Purchase.remaining_quantity > 0).scalar() or 0
        print(f"PREDICTED: {total_predicted_value}")

        from schemas.inventory import InventoryOverview
        ov = InventoryOverview(
            sku_count=int(sku_count),
            total_quantity=int(total_quantity),
            total_profit_30d=float(total_profit_30d),
            total_stock_value=float(total_stock_value),
            total_predicted_value=float(total_predicted_value)
        )
        print(f"Overview Object: {ov}")
        print("SUCCESS")
    except Exception as e:
        print(f"FATAL ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    main()

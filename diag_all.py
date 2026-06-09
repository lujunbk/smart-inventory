import os
import sys
import json
from datetime import datetime

# Add backend to path
sys.path.append("/root/yc_project/backend")

from database import SessionLocal
from services.product import ProductService
from services.prediction import PredictionService
from services.store import StoreService
from models.user import User
from schemas.product import ProductResponse

def diag_all():
    db = SessionLocal()
    try:
        store_id = 1
        # Fetch all products
        products, total = ProductService.get_products(db, page=1, page_size=2000, store_id=store_id)
        print(f"Testing {len(products)} products...")
        
        product_ids = [p.id for p in products]
        
        # Split into batches of 100 to avoid memory issues
        batch_size = 100
        for i in range(0, len(product_ids), batch_size):
            batch_ids = product_ids[i:i+batch_size]
            print(f"Processing batch {i//batch_size + 1} ({len(batch_ids)} products)...")
            
            stocks = ProductService.get_products_stock_batch(db, batch_ids, store_id=store_id)
            predictions = PredictionService.get_predictions_batch(db, batch_ids, store_id=store_id)
            store_prices = StoreService.get_store_product_prices_map(db, store_id, batch_ids)
            
            for pid in batch_ids:
                product = next(p for p in products if p.id == pid)
                try:
                    stock_quantity, stock_value = stocks.get(product.id, (0, 0.0))
                    prediction = predictions.get(product.id, {})
                    curr_p = prediction.get("current_price") or 0.0
                    pred_p = prediction.get("predicted_price") or 0.0
                    
                    item = ProductResponse(
                        id=product.id,
                        code=product.code,
                        name=product.name,
                        alias=product.alias,
                        category_id=product.category_id,
                        category_name=product.category.name if product.category else None,
                        status=product.status,
                        selling_price=product.selling_price,
                        store_selling_price=store_prices.get(product.id),
                        description=product.description,
                        create_time=product.create_time,
                        update_time=product.update_time,
                        stock_quantity=stock_quantity,
                        stock_value=stock_value,
                        current_price=prediction.get("current_price"),
                        predicted_price=prediction.get("predicted_price"),
                        stock_value_current=curr_p * stock_quantity,
                        stock_value_predicted=pred_p * stock_quantity,
                        trend=prediction.get("trend"),
                        confidence_score=prediction.get("confidence_score"),
                        daily_change_pct=prediction.get("daily_change_pct"),
                        pack_code=product.pack_code,
                        pack_price=float(product.pack_price) if product.pack_price else None
                    )
                    json.dumps(item.model_dump(), default=str)
                except Exception as e:
                    print(f"ERROR on product {pid} ({product.name}): {e}")
                    import traceback
                    traceback.print_exc()

        print("Diagnosis complete.")

    finally:
        db.close()

if __name__ == "__main__":
    diag_all()

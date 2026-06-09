import os
import sys

# Add backend to path
sys.path.append("/root/yc_project/backend")

from database import SessionLocal
from services.product import ProductService
from services.prediction import PredictionService
from services.store import StoreService
from models.user import User

def diag():
    db = SessionLocal()
    try:
        print("Checking user admin...")
        user = db.query(User).filter_by(username='admin').first()
        if not user:
            print("User admin not found!")
            return
        
        print(f"User role: {user.role}")
        
        store_id = 1
        print(f"Testing get_products for store_id={store_id}...")
        try:
            products, total = ProductService.get_products(db, page=1, page_size=20, store_id=store_id)
            print(f"Products found: {len(products)}, total: {total}")
            
            product_ids = [p.id for p in products]
            print(f"Product IDs: {product_ids}")
            
            if product_ids:
                print("Testing gets_products_stock_batch...")
                stocks = ProductService.get_products_stock_batch(db, product_ids, store_id=store_id)
                print(f"Stocks fetched: {len(stocks)}")
                
                print("Testing get_predictions_batch...")
                preds = PredictionService.get_predictions_batch(db, product_ids, store_id=store_id)
                print(f"Predictions fetched: {len(preds)}")
        except Exception as e:
            import traceback
            print(f"Error in ProductService/PredictionService: {e}")
            traceback.print_exc()

    finally:
        db.close()

if __name__ == "__main__":
    diag()

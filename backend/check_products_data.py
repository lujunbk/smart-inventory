import sys
import os
import traceback
sys.path.append(os.getcwd())

from database import SessionLocal
from services.product import ProductService
from services.prediction import PredictionService
from schemas.product import ProductResponse

def check_all_products():
    db = SessionLocal()
    try:
        products, total = ProductService.get_products(db, page=1, page_size=2000)
        print(f"Total products: {total}")
        for i, p in enumerate(products):
            try:
                stock_quantity, stock_value = ProductService.get_product_stock(db, p.id)
                prediction = PredictionService.get_prediction(db, p.id)
                
                ProductResponse(
                    id=p.id,
                    code=p.code,
                    name=p.name,
                    alias=p.alias,
                    category_id=p.category_id,
                    category_name=p.category.name if p.category else None,
                    status=p.status,
                    create_time=p.create_time,
                    stock_quantity=stock_quantity,
                    stock_value=stock_value,
                    current_price=prediction.get("current_price"),
                    predicted_price=prediction.get("predicted_price"),
                    trend=prediction.get("trend")
                )
            except Exception as e:
                print(f"Error on product {p.id} ({p.name}): {e}")
                # traceback.print_exc()
        print("Check completed.")
    finally:
        db.close()

if __name__ == "__main__":
    check_all_products()

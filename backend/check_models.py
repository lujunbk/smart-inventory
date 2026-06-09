
from models.product import Product
from models.price import PricePrediction, PriceRecord
from models.inventory import Purchase, Recycle

def check_model(model_cls):
    print(f"\nChecking Model: {model_cls.__name__}")
    print(f"Table name: {model_cls.__tablename__}")
    print("Columns in mapper:")
    for col in model_cls.__mapper__.columns:
        print(f"  - {col.key} (name: {col.name})")
    
    # Check for duplicate names
    names = [col.name for col in model_cls.__mapper__.columns]
    if len(set(names)) != len(names):
        print(f"!!! DUPLICATE COLUMN NAMES FOUND in {model_cls.__name__} mapper !!!")
        seen = set()
        dups = [x for x in names if x in seen or seen.add(x)]
        print(f"Duplicates: {dups}")

if __name__ == "__main__":
    for m in [Product, PricePrediction, PriceRecord, Purchase, Recycle]:
        check_model(m)

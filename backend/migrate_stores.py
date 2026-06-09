import os
import sys

# 将当前目录添加到系统路径
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from database import engine, SessionLocal, Base
from models import Store, Purchase, Recycle, InventoryAdjustment, PriceRecord, StoreProductPrice
from sqlalchemy import text, inspect

def migrate():
    print("Starting store migration...")
    # 1. 创建新表 (Store, StoreProductPrice)
    Base.metadata.create_all(bind=engine)
    print("Checked/Created new tables.")

    # 2. 检查并添加 store_id 列
    inspector = inspect(engine)
    tables_to_check = {
        "purchases": "store_id",
        "recycles": "store_id",
        "inventory_adjustments": "store_id",
        "price_records": "store_id"
    }

    with engine.connect() as conn:
        for table_name, column_name in tables_to_check.items():
            columns = [c['name'] for c in inspector.get_columns(table_name)]
            if column_name not in columns:
                print(f"Adding column {column_name} to {table_name}...")
                try:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} INTEGER"))
                    conn.commit()
                except Exception as e:
                    print(f"Error adding column to {table_name}: {e}")
            else:
                print(f"Column {column_name} already exists in {table_name}.")
    
    # 3. 初始化默认门店
    db = SessionLocal()
    try:
        default_store = db.query(Store).filter(Store.name == "总店").first()
        if not default_store:
            print("Creating default store...")
            default_store = Store(
                name="总店",
                code="STORE-001",
                is_default=True,
                is_active=True,
                address="总部地址"
            )
            db.add(default_store)
            db.commit()
            db.refresh(default_store)
        
        # 4. 更新现有记录的 store_id
        print("Linking existing records to default store...")
        for table_name in tables_to_check.keys():
            result = db.execute(text(f"UPDATE {table_name} SET store_id = :store_id WHERE store_id IS NULL"), 
                               {"store_id": default_store.id})
            print(f"Updated {result.rowcount} rows in {table_name}.")
        
        db.commit()
        print("Data migration completed successfully.")
    except Exception as e:
        print(f"Migration error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    migrate()

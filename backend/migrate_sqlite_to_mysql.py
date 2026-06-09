import os
import sqlite3
from sqlalchemy import create_engine, MetaData, Table, select, insert
from sqlalchemy.orm import sessionmaker
from config import get_settings
from database import Base
import models # 确保所有模型已加载

def migrate_data():
    settings = get_settings()
    sqlite_db_path = "smart_inventory.db"
    
    if not os.path.exists(sqlite_db_path):
        print(f"Error: SQLite database file '{sqlite_db_path}' not found.")
        return

    # MySQL 引擎
    mysql_engine = create_engine(settings.database_url)
    MySQLSession = sessionmaker(bind=mysql_engine)
    mysql_session = MySQLSession()

    # SQLite 连接 (使用标准 sqlite3 以便灵活读取)
    sqlite_conn = sqlite3.connect(sqlite_db_path)
    sqlite_conn.row_factory = sqlite3.Row
    sqlite_cursor = sqlite_conn.cursor()

    # 获取所有表名
    # 注意：顺序很重要，由于外键约束，建议按特定顺序迁移或禁用外键检查
    tables_to_migrate = [
        "users",
        "categories",
        "products",
        "stores",
        "purchases",
        "recycles",
        "inventory_adjustments",
        "price_records",
        "price_predictions",
        "store_product_prices"
    ]

    try:
        from sqlalchemy import text
        # 禁用 MySQL 外键检查
        mysql_session.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        
        for table_name in tables_to_migrate:
            print(f"Migrating table: {table_name}...")
            
            # 检查 SQLite 中表是否存在
            sqlite_cursor.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{table_name}';")
            if not sqlite_cursor.fetchone():
                print(f"  Table '{table_name}' does not exist in SQLite, skipping.")
                continue

            # 清空 MySQL 目标表 (可选，但为了防止重复建议先清空)
            mysql_session.execute(text(f"TRUNCATE TABLE {table_name};"))
            
            # 从 SQLite 读取数据
            sqlite_cursor.execute(f"SELECT * FROM {table_name}")
            rows = sqlite_cursor.fetchall()
            
            if not rows:
                print(f"  Table '{table_name}' is empty.")
                continue

            # 转换为字典列表
            data = [dict(row) for row in rows]
            
            # 插入数据到 MySQL
            # 使用 SQLAlchemy Core 进行批量插入
            meta = MetaData()
            table = Table(table_name, meta, autoload_with=mysql_engine)
            
            # 分批插入以避免大数据块问题
            batch_size = 500
            for i in range(0, len(data), batch_size):
                batch = data[i:i + batch_size]
                mysql_session.execute(insert(table), batch)
            
            print(f"  Successfully migrated {len(data)} rows to {table_name}.")

        # 启用 MySQL 外键检查
        mysql_session.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        mysql_session.commit()
        print("\nData migration completed successfully!")

    except Exception as e:
        print(f"\nAn error occurred during migration: {e}")
        mysql_session.rollback()
    finally:
        sqlite_conn.close()
        mysql_session.close()

if __name__ == "__main__":
    migrate_data()

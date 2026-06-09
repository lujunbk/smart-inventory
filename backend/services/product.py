"""
商品服务模块
处理商品 CRUD、分类管理、Excel 导入等逻辑
"""

from typing import List, Optional, Tuple, Dict
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
import pandas as pd
from io import BytesIO

from models.product import Product, Category
from models.inventory import Purchase
from models.price import PricePrediction
from schemas.product import ProductCreate, ProductUpdate, ProductResponse


class ProductService:
    """商品服务类"""
    
    @staticmethod
    def get_product_by_name_or_code(db: Session, identifier: str, store_id: Optional[int] = None) -> Optional[Product]:
        """
        根据名称或编号获取商品，支持模糊匹配和清理。
        匹配优先级：精确匹配 > 别名匹配 > 去干扰字符模糊匹配
        """
        if not identifier:
            return None
        
        import re
        clean_name = identifier.strip()
        
        # 1. 完全匹配名称或编号
        query = db.query(Product).filter(
            or_(Product.name == clean_name, Product.code == clean_name)
        )
        if store_id:
            query = query.filter(Product.store_id == store_id)
        product = query.first()
        if product:
            return product
            
        # 2. 尝试别名匹配
        query = db.query(Product).filter(
            or_(Product.alias == clean_name, Product.alias.like(f"%{clean_name}%"))
        )
        if store_id:
            query = query.filter(Product.store_id == store_id)
        product = query.first()
        if product:
            return product

        # 3. 去除常见干扰字符后做 LIKE 模糊匹配
        # NOTE: 不再使用 func.replace 全表扫描，改为 LIKE 降低开销
        base_name = re.sub(r'[\s\(\)\uff08\uff09\-\_\.]', '', clean_name)
        if base_name and len(base_name) >= 4:
            query = db.query(Product).filter(
                Product.name.like(f"%{base_name}%")
            )
            if store_id:
                query = query.filter(Product.store_id == store_id)
            product = query.first()
            if product:
                return product
            
        return None


    @staticmethod
    def get_product_by_id(db: Session, product_id: int) -> Optional[Product]:
        """根据 ID 获取商品"""
        return db.query(Product).filter(Product.id == product_id).first()
    
    @staticmethod
    def get_product_by_code(db: Session, code: str, store_id: Optional[int] = None) -> Optional[Product]:
        """根据编号获取商品 (可选按门店筛选)"""
        query = db.query(Product).filter(Product.code == code)
        if store_id:
            query = query.filter(Product.store_id == store_id)
        return query.first()
    
    @staticmethod
    def get_products(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        category_id: Optional[int] = None,
        status: Optional[int] = None,
        store_id: Optional[int] = None
    ) -> Tuple[List[Product], int]:
        """
        获取商品列表（分页、搜索、筛选）
        返回 (商品列表, 总数)
        """
        query = db.query(Product)
        
        # 门店隔离
        if store_id:
            query = query.filter(Product.store_id == store_id)
        
        # 搜索条件
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(
                or_(
                    Product.name.like(search_pattern),
                    Product.code.like(search_pattern),
                    Product.alias.like(search_pattern)
                )
            )
        
        # 分类筛选
        if category_id:
            query = query.filter(Product.category_id == category_id)
        
        # 状态筛选
        if status is not None:
            query = query.filter(Product.status == status)
        
        # 总数
        total = query.count()
        
        # 分页
        offset = (page - 1) * page_size
        products = query.order_by(Product.create_time.desc()).offset(offset).limit(page_size).all()
        
        return products, total
    
    @staticmethod
    def create_product(db: Session, product_data: ProductCreate, store_id: Optional[int] = None) -> Optional[Product]:
        """
        创建商品
        如果编号已存在返回 None
        """
        # 优先使用传入的 store_id，如果没有则可能存在于 product_data 中（由于 schema 还没改，这里先做兼容）
        target_store_id = store_id
        
        # 检查同门店下编号是否重复
        existing = db.query(Product).filter(
            Product.code == product_data.code,
            Product.store_id == target_store_id
        ).first()
        if existing:
            return None
        
        product = Product(
            code=product_data.code,
            name=product_data.name,
            alias=product_data.alias,
            category_id=product_data.category_id,
            selling_price=product_data.selling_price,
            pack_code=product_data.pack_code,
            pack_price=product_data.pack_price,
            description=product_data.description,
            status=1,
            store_id=target_store_id
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        return product
    
    @staticmethod
    def update_product(db: Session, product_id: int, product_data: ProductUpdate) -> Optional[Product]:
        """更新商品"""
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return None
        
        update_data = product_data.model_dump(exclude_unset=True)
        # Handle specific fields if needed, but model_dump(exclude_unset=True) should cover them
        for key, value in update_data.items():
            setattr(product, key, value)
        
        db.commit()
        db.refresh(product)
        return product
    
    @staticmethod
    def delete_product(db: Session, product_id: int) -> Tuple[bool, str]:
        """
        删除商品
        如果有库存或历史记录，仅停用
        返回 (是否成功, 消息)
        """
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return False, "商品不存在"
        
        # 检查是否有库存（剩余数量 > 0 的进货记录）
        has_stock = db.query(Purchase).filter(
            Purchase.product_id == product_id,
            Purchase.remaining_quantity > 0
        ).first()
        
        if has_stock:
            # 有库存，仅停用
            product.status = 0
            db.commit()
            return True, "商品有库存，已停用而非删除"
        
        # 无库存，可以删除
        db.delete(product)
        db.commit()
        return True, "商品已删除"
    
    @staticmethod
    def import_from_excel(db: Session, file_content: bytes, store_id: Optional[int] = None) -> Tuple[int, List[str]]:
        """
        从 Excel 导入商品
        支持两种格式：
        1. 有表头：编号, 名称, 别名, 分类
        2. 无表头或英文表头：按列位置读取（A=编号, B=名称, C=别名, D=分类）
        返回 (成功数量, 错误信息列表)
        """
        errors = []
        success_count = 0
        
        try:
            df = pd.read_excel(BytesIO(file_content), header=None)
            
            if df.empty:
                return 0, ["Excel 文件为空"]
            
            # 检测第一行是否为表头
            first_row = df.iloc[0].astype(str).tolist()
            has_header = any(col in first_row for col in ["编号", "名称", "code", "name"])
            
            if has_header:
                # 有表头，重新读取
                df = pd.read_excel(BytesIO(file_content))
                # 尝试映射列名
                col_mapping = {}
                for col in df.columns:
                    col_lower = str(col).lower().strip()
                    if col_lower in ["编号", "code", "商品编号"]:
                        col_mapping["code"] = col
                    elif col_lower in ["名称", "name", "商品名称"]:
                        col_mapping["name"] = col
                    elif col_lower in ["别名", "alias"]:
                        col_mapping["alias"] = col
                    elif col_lower in ["分类", "category"]:
                        col_mapping["category"] = col
                
                if "code" not in col_mapping or "name" not in col_mapping:
                    return 0, ["Excel 缺少必需列（编号/名称），请检查表头"]
                
                start_row = 0
            else:
                # 无表头，按列位置
                col_mapping = {
                    "code": 0,
                    "name": 1,
                    "alias": 2 if len(df.columns) > 2 else None,
                    "category": 3 if len(df.columns) > 3 else None
                }
                start_row = 0
            
            for idx in range(start_row, len(df)):
                row = df.iloc[idx]
                line_num = idx + 1 + (1 if has_header else 0)  # Excel 行号
                
                try:
                    if has_header:
                        code = str(row.get(col_mapping["code"], "")).strip()
                        name = str(row.get(col_mapping["name"], "")).strip()
                        alias_val = row.get(col_mapping.get("alias"), None)
                        alias = str(alias_val).strip() if alias_val is not None and pd.notna(alias_val) and str(alias_val).strip() != "nan" else None
                    else:
                        code = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ""
                        name = str(row.iloc[1]).strip() if len(row) > 1 and pd.notna(row.iloc[1]) else ""
                        alias = str(row.iloc[2]).strip() if len(row) > 2 and pd.notna(row.iloc[2]) and str(row.iloc[2]).strip() != "nan" else None
                    
                    # 清理 nan 字符串
                    if code.lower() == "nan":
                        code = ""
                    if name.lower() == "nan":
                        name = ""
                    if alias and alias.lower() == "nan":
                        alias = None
                    
                    if not code or not name:
                        errors.append(f"第{line_num}行: 编号或名称为空")
                        continue
                    
                    # 检查同门店下编号是否重复
                    existing = db.query(Product).filter(
                        Product.code == code,
                        Product.store_id == store_id
                    ).first()
                    if existing:
                        errors.append(f"第{line_num}行: 编号 {code} 在本门店已存在")
                        continue
                    
                    # 处理分类
                    cat_name = ""
                    if has_header and col_mapping.get("category"):
                         cat_name = str(row.get(col_mapping["category"], "")).strip()
                    elif not has_header and len(row) > 3:
                         cat_name = str(row.iloc[3]).strip()
                    
                    category_id = None
                    if cat_name and cat_name.lower() != "nan":
                        category = db.query(Category).filter(
                            Category.name == cat_name,
                            Category.store_id == store_id
                        ).first()
                        if not category:
                            # 自动在本门店创建分类
                            category = Category(name=cat_name, store_id=store_id)
                            db.add(category)
                            db.flush() 
                        category_id = category.id

                    # 创建商品
                    product = Product(
                        code=code,
                        name=name,
                        alias=alias,
                        category_id=category_id,
                        status=1,
                        store_id=store_id
                    )
                    db.add(product)
                    success_count += 1
                    
                except Exception as row_err:
                    errors.append(f"第{line_num}行: 解析失败 - {str(row_err)}")
                    continue
            
            db.commit()
            return success_count, errors
            
        except Exception as e:
            db.rollback()
            return 0, [f"Excel 解析错误: {str(e)}"]
    
    @staticmethod
    def get_product_stock(db: Session, product_id: int, store_id: Optional[int] = None) -> Tuple[int, float]:
        """
        获取单个商品库存数量和库存价值
        """
        results = ProductService.get_products_stock_batch(db, [product_id], store_id=store_id)
        return results.get(product_id, (0, 0.0))

    @staticmethod
    def get_products_stock_batch(db: Session, product_ids: List[int], store_id: Optional[int] = None) -> Dict[int, Tuple[int, float]]:
        """
        批量获取商品的库存数量和价值
        """
        if not product_ids:
            return {}
            
        query = db.query(
            Purchase.product_id,
            func.sum(Purchase.remaining_quantity).label("quantity"),
            func.sum(Purchase.remaining_quantity * Purchase.purchase_price).label("value")
        ).filter(
            Purchase.product_id.in_(product_ids),
            Purchase.remaining_quantity > 0
        )
        
        if store_id:
            query = query.filter(Purchase.store_id == store_id)
            
        results = query.group_by(Purchase.product_id).all()
        
        stock_map = {r.product_id: (int(r.quantity or 0), float(r.value or 0.0)) for r in results}
        
        # 确保所有请求的 ID 都在结果中（即使没库存）
        # 确保所有请求的 ID 都 在结果中（即使没库存）
        return {pid: stock_map.get(pid, (0, 0.0)) for pid in product_ids}
    
    # ============ 分类相关方法 ============
    
    @staticmethod
    def get_categories(db: Session, parent_id: Optional[int] = None, store_id: Optional[int] = None) -> List[Category]:
        """获取分类列表及统计数据"""
        from models.product import Product, Category
        from models.inventory import Purchase
        from models.price import PricePrediction, PriceRecord
        from sqlalchemy import func

        # 1. 获取各商品库存汇总
        stock_query = db.query(
            Purchase.product_id,
            func.sum(Purchase.remaining_quantity).label("total_qty")
        ).filter(Purchase.remaining_quantity > 0)
        
        if store_id:
            stock_query = stock_query.filter(Purchase.store_id == store_id)
            
        stock_subq = stock_query.group_by(Purchase.product_id).subquery()

        # 2. 获取各商品当前行情价
        latest_price_date_subq = db.query(
            PriceRecord.product_id,
            func.max(PriceRecord.record_date).label("max_date")
        ).group_by(PriceRecord.product_id).subquery()

        current_price_subq = db.query(
            PriceRecord.product_id,
            PriceRecord.price.label("price")
        ).join(
            latest_price_date_subq,
            (PriceRecord.product_id == latest_price_date_subq.c.product_id) & 
            (PriceRecord.record_date == latest_price_date_subq.c.max_date)
        ).subquery()

        # 2.5 获取各商品最新一次进货价 (作为回退基准)
        latest_pur_subq = db.query(
            Purchase.product_id,
            func.max(Purchase.purchase_date).label("max_date")
        ).group_by(Purchase.product_id).subquery()
        
        pur_price_subq = db.query(
            Purchase.product_id,
            Purchase.purchase_price.label("price")
        ).join(
            latest_pur_subq,
            (Purchase.product_id == latest_pur_subq.c.product_id) &
            (Purchase.purchase_date == latest_pur_subq.c.max_date)
        ).subquery()

        # 3. 获取最新预测价 (避免 1:N 导致的行翻倍)
        latest_pred_query = db.query(
            PricePrediction.product_id,
            func.max(PricePrediction.predict_date).label("max_date")
        )
        if store_id:
            latest_pred_query = latest_pred_query.filter(PricePrediction.store_id == store_id)
            
        latest_pred_subq = latest_pred_query.group_by(PricePrediction.product_id).subquery()

        prediction_subq_query = db.query(
            PricePrediction.product_id,
            PricePrediction.predicted_price
        ).join(
            latest_pred_subq,
            (PricePrediction.product_id == latest_pred_subq.c.product_id) &
            (PricePrediction.predict_date == latest_pred_subq.c.max_date)
        )
        if store_id:
            prediction_subq_query = prediction_subq_query.filter(PricePrediction.store_id == store_id)
            
        prediction_subq = prediction_subq_query.subquery()

        # 4. 汇总商品基础数据 (确保 1:1)
        product_base_query = db.query(
            Product.id,
            Product.category_id,
            func.coalesce(stock_subq.c.total_qty, 0).label("qty"),
            func.coalesce(current_price_subq.c.price, pur_price_subq.c.price, Product.selling_price, 0).label("current_p"),
            func.coalesce(prediction_subq.c.predicted_price, current_price_subq.c.price, pur_price_subq.c.price, Product.selling_price, 0).label("predicted_p")
        )
        
        if store_id:
            product_base_query = product_base_query.filter(Product.store_id == store_id)
            
        product_base = product_base_query.outerjoin(
            stock_subq, Product.id == stock_subq.c.product_id
        ).outerjoin(
            current_price_subq, Product.id == current_price_subq.c.product_id
        ).outerjoin(
            pur_price_subq, Product.id == pur_price_subq.c.product_id
        ).outerjoin(
            prediction_subq, Product.id == prediction_subq.c.product_id
        ).subquery()

        # 5. 按分类聚合
        cat_stats = db.query(
            product_base.c.category_id,
            func.count(product_base.c.id).label("product_count"),
            func.sum(product_base.c.qty).label("total_quantity"),
            func.sum(product_base.c.qty * product_base.c.current_p).label("stock_value_current"),
            func.avg(product_base.c.current_p).label("avg_current_price"),
            func.sum(product_base.c.qty * product_base.c.predicted_p).label("stock_value_predicted"),
            func.avg(product_base.c.predicted_p).label("avg_predicted_price")
        ).group_by(product_base.c.category_id).subquery()

        # 6. 关联分类表并返回
        query = db.query(Category, cat_stats).outerjoin(
            cat_stats, Category.id == cat_stats.c.category_id
        )
        
        if store_id:
            query = query.filter(Category.store_id == store_id)
            
        if parent_id is not None:
            query = query.filter(Category.parent_id == parent_id)
            
        rows = query.all()
        
        categories = []
        for row in rows:
            cat = row[0]
            cat.product_count = row.product_count or 0
            cat.total_quantity = int(row.total_quantity or 0)
            cat.stock_value_current = float(row.stock_value_current or 0)
            cat.avg_current_price = float(row.avg_current_price or 0)
            cat.stock_value_predicted = float(row.stock_value_predicted or 0)
            cat.avg_predicted_price = float(row.avg_predicted_price or 0)
            categories.append(cat)
            
        return categories
    
    @staticmethod
    def create_category(db: Session, name: str, parent_id: Optional[int] = None, description: Optional[str] = None, store_id: Optional[int] = None) -> Optional[Category]:
        """创建分类"""
        # 检查重名
        existing = db.query(Category).filter(
            Category.name == name,
            Category.store_id == store_id
        ).first()
        if existing:
            return None
            
        category = Category(
            name=name,
            parent_id=parent_id,
            description=description,
            store_id=store_id
        )
        db.add(category)
        db.commit()
        db.refresh(category)
        return category
    
    @staticmethod
    def update_category(
        db: Session, 
        category_id: int, 
        name: Optional[str] = None, 
        parent_id: Optional[int] = None, 
        description: Optional[str] = None
    ) -> Optional[Category]:
        """更新分类"""
        category = db.query(Category).filter(Category.id == category_id).first()
        if not category:
            return None
            
        if name is not None:
            category.name = name
        if parent_id is not None:
            category.parent_id = parent_id
        if description is not None:
            category.description = description
            
        db.commit()
        db.refresh(category)
        return category

    @staticmethod
    def delete_category(db: Session, category_id: int) -> Tuple[bool, str]:
        """删除分类"""
        category = db.query(Category).filter(Category.id == category_id).first()
        if not category:
            return False, "分类不存在"
        
        # 检查是否有子分类
        has_children = db.query(Category).filter(Category.parent_id == category_id).first()
        if has_children:
            return False, "存在子分类，无法删除"
        
        # 检查是否有商品
        has_products = db.query(Product).filter(Product.category_id == category_id).first()
        if has_products:
            return False, "存在关联商品，无法删除"
        
        db.delete(category)
        db.commit()
        return True, "删除成功"

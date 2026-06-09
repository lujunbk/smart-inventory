"""
门店服务模块
处理门店管理、各门店售价覆盖等逻辑
"""

from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func
from models.user import User
from models.store import Store, StoreProductPrice
from schemas.store import StoreCreate, StoreUpdate, StoreProductPriceSet

class StoreService:
    """门店服务类"""
    
    @staticmethod
    def get_stores(db: Session, current_user: User, include_inactive: bool = False) -> List[Store]:
        """获取门店列表（按权限过滤）"""
        query = db.query(Store)
        if not include_inactive:
            query = query.filter(Store.is_active == True)
            
        # 如果不是超级管理员，只返回管理的门店
        if current_user.role != "super_admin":
            query = query.join(Store.managers).filter(User.id == current_user.id)
            
        return query.order_by(Store.id.asc()).all()

    @staticmethod
    def check_store_access(db: Session, current_user: User, store_id: int) -> bool:
        """检查用户是否有权访问该门店"""
        if current_user.role == "super_admin":
            return True
            
        return db.query(Store).join(Store.managers).filter(
            Store.id == store_id,
            User.id == current_user.id
        ).first() is not None

    @staticmethod
    def get_store_by_id(db: Session, store_id: int) -> Optional[Store]:
        """根据ID获取门店"""
        return db.query(Store).filter(Store.id == store_id).first()

    @staticmethod
    def create_store(db: Session, store_data: StoreCreate) -> Store:
        """创建门店"""
        # 如果设为默认，先取消其他默认
        if store_data.is_default:
            db.query(Store).update({Store.is_default: False})
        
        # 提取管理员ID
        manager_ids = store_data.manager_ids
        data = store_data.model_dump(exclude={"manager_ids"})
        
        store = Store(**data)
        
        # 处理管理员
        if manager_ids:
            managers = db.query(User).filter(User.id.in_(manager_ids)).all()
            store.managers = managers
            
        db.add(store)
        db.commit()
        db.refresh(store)
        return store

    @staticmethod
    def update_store(db: Session, store_id: int, store_data: StoreUpdate) -> Optional[Store]:
        """更新门店"""
        store = db.query(Store).filter(Store.id == store_id).first()
        if not store:
            return None
        
        update_data = store_data.model_dump(exclude_unset=True)
        
        # 如果更新为默认，先取消其他默认
        if update_data.get('is_default'):
            db.query(Store).filter(Store.id != store_id).update({Store.is_default: False})
        
        # 处理管理员更新
        if 'manager_ids' in update_data:
            manager_ids = update_data.pop('manager_ids')
            if manager_ids is not None:
                managers = db.query(User).filter(User.id.in_(manager_ids)).all()
                store.managers = managers
            
        for key, value in update_data.items():
            setattr(store, key, value)
            
        db.commit()
        db.refresh(store)
        return store

    @staticmethod
    def set_product_price(db: Session, price_data: StoreProductPriceSet) -> StoreProductPrice:
        """设置门店商品特定售价"""
        # 检查是否已存在覆盖
        price_record = db.query(StoreProductPrice).filter(
            StoreProductPrice.store_id == price_data.store_id,
            StoreProductPrice.product_id == price_data.product_id
        ).first()
        
        if price_record:
            price_record.selling_price = price_data.selling_price
        else:
            price_record = StoreProductPrice(**price_data.model_dump())
            db.add(price_record)
            
        db.commit()
        db.refresh(price_record)
        return price_record

    @staticmethod
    def get_product_price(db: Session, store_id: int, product_id: int) -> Optional[float]:
        """获取门店商品特定售价"""
        price_record = db.query(StoreProductPrice).filter(
            StoreProductPrice.store_id == store_id,
            StoreProductPrice.product_id == product_id
        ).first()
        
        if price_record:
            return float(price_record.selling_price)
        return None

    @staticmethod
    def get_store_product_prices_map(db: Session, store_id: int, product_ids: List[int]) -> dict:
        """批量获取门店商品售价映射"""
        prices = db.query(StoreProductPrice).filter(
            StoreProductPrice.store_id == store_id,
            StoreProductPrice.product_id.in_(product_ids)
        ).all()
        return {p.product_id: float(p.selling_price) for p in prices}

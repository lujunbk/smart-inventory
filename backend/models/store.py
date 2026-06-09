"""
门店模型
定义门店基本信息及门店商品价格覆盖表
"""

from sqlalchemy import Column, Integer, String, DateTime, Text, Numeric, ForeignKey, Boolean, Table
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base

# 门店管理员关联表
store_managers = Table(
    "store_managers",
    Base.metadata,
    Column("store_id", Integer, ForeignKey("stores.id"), primary_key=True),
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True)
)

class Store(Base):
    """门店模型"""
    __tablename__ = "stores"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False, comment="门店名称")
    code = Column(String(50), unique=True, nullable=True, comment="门店编号")
    address = Column(String(255), nullable=True, comment="地址")
    contact = Column(String(50), nullable=True, comment="联系人")
    phone = Column(String(20), nullable=True, comment="联系电话")
    is_active = Column(Boolean, default=True, comment="是否激活")
    is_default = Column(Boolean, default=False, comment="是否默认门店")
    create_time = Column(DateTime, server_default=func.now(), comment="创建时间")
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间")

    # 关联关系
    products = relationship("Product", back_populates="store")
    purchases = relationship("Purchase", back_populates="store")
    recycles = relationship("Recycle", back_populates="store")
    adjustments = relationship("InventoryAdjustment", back_populates="store")
    product_prices = relationship("StoreProductPrice", back_populates="store")
    managers = relationship("User", secondary=store_managers, backref="managed_stores")

    def __repr__(self):
        return f"<Store(id={self.id}, name={self.name})>"

class StoreProductPrice(Base):
    """门店商品价格覆盖表"""
    __tablename__ = "store_product_prices"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    selling_price = Column(Numeric(10, 2), nullable=False, comment="在该门店的售价")
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # 关联关系
    store = relationship("Store", back_populates="product_prices")
    product = relationship("Product", backref="store_prices")

    def __repr__(self):
        return f"<StoreProductPrice(store_id={self.store_id}, product_id={self.product_id}, price={self.selling_price})>"

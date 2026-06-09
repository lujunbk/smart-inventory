"""
商品和分类模型
定义商品表和分类表结构
"""

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Numeric, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


class Category(Base):
    """商品分类表"""
    __tablename__ = "categories"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="分类名称")
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True, comment="父分类ID")
    description = Column(Text, nullable=True, comment="分类描述")
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=True, index=True, comment="所属门店ID")
    
    # 自引用关系：父分类
    parent = relationship("Category", remote_side=[id], backref="children")
    # 该分类下的商品
    products = relationship("Product", back_populates="category")
    store = relationship("Store", backref="categories")
    
    __table_args__ = (
        UniqueConstraint('name', 'store_id', name='_category_name_store_uc'),
    )
    
    def __repr__(self):
        return f"<Category(id={self.id}, name={self.name})>"


class Product(Base):
    """商品表"""
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    code = Column(String(50), nullable=False, index=True, comment="商品编号")
    name = Column(String(200), nullable=False, index=True, comment="商品名称")
    alias = Column(String(200), nullable=True, comment="商品别名")
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True, index=True, comment="分类ID")
    status = Column(Integer, default=1, comment="状态：1启用 0停用")
    selling_price = Column(Numeric(10, 2), nullable=True, comment="销售价格")
    pack_code = Column(String(50), nullable=True, index=True, comment="包条码")
    pack_price = Column(Numeric(10, 2), nullable=True, comment="包价格")
    description = Column(Text, nullable=True, comment="备注/描述")
    create_time = Column(DateTime, server_default=func.now(), comment="创建时间")
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment="更新时间")
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=True, index=True, comment="所属门店ID")
    
    # 关联关系
    category = relationship("Category", back_populates="products")
    store = relationship("Store", back_populates="products")
    purchases = relationship("Purchase", back_populates="product")
    recycles = relationship("Recycle", back_populates="product")
    price_records = relationship("PriceRecord", back_populates="product")
    predictions = relationship("PricePrediction", back_populates="product")
    adjustments = relationship("InventoryAdjustment", back_populates="product")
    
    __table_args__ = (
        UniqueConstraint('code', 'store_id', name='_code_store_uc'),
    )

    def __repr__(self):
        return f"<Product(id={self.id}, code={self.code}, name={self.name})>"

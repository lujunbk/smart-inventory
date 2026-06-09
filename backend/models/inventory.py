"""
库存相关模型
定义进货、回收、库存调整表结构
"""

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Numeric, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import enum


class AdjustType(str, enum.Enum):
    """库存调整类型"""
    ADD = "add"           # 增加
    SUBTRACT = "subtract" # 减少
    SET = "set"           # 设置为


class PurchaseStatus(str, enum.Enum):
    """进货记录状态"""
    PENDING = "pending"     # 待进货（计划中）
    COMPLETED = "completed" # 已进货（已入库增加库存）
    CANCELLED = "cancelled" # 已取消


class Purchase(Base):
    """
    进货记录表
    记录每次进货的商品、价格、数量等信息
    用于追踪进货成本和库存来源（FIFO 成本核算）
    """
    __tablename__ = "purchases"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    order_id = Column(String(50), nullable=True, index=True, comment="订单ID，同一订单的记录共享此ID")
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True, comment="商品ID")
    purchase_price = Column(Numeric(10, 2), nullable=False, comment="进货单价")
    quantity = Column(Integer, nullable=False, comment="进货数量")
    predicted_price = Column(Numeric(10, 2), nullable=True, comment="预测价格")
    predicted_profit = Column(Numeric(10, 2), nullable=True, comment="预计收益")
    remaining_quantity = Column(Integer, nullable=False, default=0, comment="剩余数量（用于FIFO）")
    status = Column(String(20), nullable=False, default=PurchaseStatus.COMPLETED, index=True, comment="状态")
    purchase_date = Column(DateTime, server_default=func.now(), index=True, comment="进货日期")
    note = Column(Text, nullable=True, comment="备注")
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=True, index=True, comment="所属门店ID")
    
    # 关联关系
    product = relationship("Product", back_populates="purchases")
    store = relationship("Store", back_populates="purchases")
    
    def __repr__(self):
        return f"<Purchase(id={self.id}, order_id={self.order_id}, product_id={self.product_id}, quantity={self.quantity})>"


class Recycle(Base):
    """
    回收/销售记录表
    记录商品回收或销售的信息
    实际收益通过 FIFO 成本核算计算
    """
    __tablename__ = "recycles"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    order_id = Column(String(50), nullable=True, index=True, comment="订单ID，同一订单的记录共享此ID")
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True, comment="商品ID")
    recycle_price = Column(Numeric(10, 2), nullable=False, comment="回收单价")
    quantity = Column(Integer, nullable=False, comment="回收数量")
    cost_price = Column(Numeric(10, 2), nullable=False, comment="成本单价（FIFO加权）")
    actual_profit = Column(Numeric(10, 2), nullable=False, comment="实际收益")
    recycle_date = Column(DateTime, server_default=func.now(), index=True, comment="回收日期")
    note = Column(Text, nullable=True, comment="备注")
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=True, index=True, comment="所属门店ID")
    
    # 关联关系
    product = relationship("Product", back_populates="recycles")
    store = relationship("Store", back_populates="recycles")
    
    def __repr__(self):
        return f"<Recycle(id={self.id}, order_id={self.order_id}, product_id={self.product_id}, quantity={self.quantity})>"


class InventoryAdjustment(Base):
    """
    库存调整记录表
    记录手动调整库存的历史
    """
    __tablename__ = "inventory_adjustments"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True, comment="商品ID")
    adjust_type = Column(Enum(AdjustType), nullable=False, comment="调整类型")
    quantity = Column(Integer, nullable=False, comment="调整数量")
    reason = Column(String(50), nullable=False, comment="调整原因")
    note = Column(Text, nullable=True, comment="备注")
    operator = Column(String(50), nullable=True, comment="操作人")
    create_time = Column(DateTime, server_default=func.now(), comment="创建时间")
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=True, index=True, comment="所属门店ID")
    
    # 关联关系
    product = relationship("Product", back_populates="adjustments")
    store = relationship("Store", back_populates="adjustments")
    
    def __repr__(self):
        return f"<InventoryAdjustment(id={self.id}, product_id={self.product_id}, type={self.adjust_type})>"

"""
价格相关模型
定义价格记录和预测结果表结构
"""

from sqlalchemy import Column, Integer, DateTime, ForeignKey, Text, Numeric, Enum, Date, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import enum


class TrendType(str, enum.Enum):
    """趋势类型"""
    UP = "up"         # 上涨
    DOWN = "down"     # 下跌
    STABLE = "stable" # 平稳


class VolatilityLevel(str, enum.Enum):
    """波动性等级"""
    LOW = "low"       # 低波动
    MEDIUM = "medium" # 中等波动
    HIGH = "high"     # 高波动


class PriceRecord(Base):
    """
    价格记录表
    记录商品历史价格，用于预测分析
    """
    __tablename__ = "price_records"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True, comment="商品ID")
    price = Column(Numeric(10, 2), nullable=False, comment="价格")
    record_date = Column(Date, nullable=False, index=True, comment="记录日期")
    note = Column(Text, nullable=True, comment="备注")
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=True, index=True, comment="所属门店ID")
    
    # 关联关系
    product = relationship("Product", back_populates="price_records")
    store = relationship("Store")
    
    def __repr__(self):
        return f"<PriceRecord(id={self.id}, product_id={self.product_id}, price={self.price})>"


class PricePrediction(Base):
    """
    价格预测表
    存储 AI 预测结果
    """
    __tablename__ = "price_predictions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True, comment="商品ID")
    predicted_price = Column(Numeric(10, 2), nullable=False, comment="预测价格")
    confidence_score = Column(Numeric(5, 2), nullable=False, comment="置信度(0-100)")
    trend = Column(Enum(TrendType), nullable=False, comment="趋势方向")
    volatility = Column(Enum(VolatilityLevel), nullable=False, comment="波动性")
    predict_date = Column(Date, nullable=False, index=True, comment="预测日期")
    expire_date = Column(Date, nullable=False, comment="过期日期")
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=True, index=True, comment="所属门店ID")
    
    # 关联关系
    product = relationship("Product", back_populates="predictions")
    store = relationship("Store")
    
    __table_args__ = (
        UniqueConstraint('product_id', 'store_id', name='_prod_store_pred_uc'),
    )

    def __repr__(self):
        return f"<PricePrediction(id={self.id}, product_id={self.product_id}, price={self.predicted_price})>"

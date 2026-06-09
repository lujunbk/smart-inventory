"""
价格相关的请求/响应模型
"""

from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional, List


class PriceRecordCreate(BaseModel):
    """创建价格记录请求"""
    product_id: int = Field(..., description="商品ID")
    price: float = Field(..., gt=0, description="价格")
    record_date: date = Field(..., description="记录日期")
    note: Optional[str] = Field(None, description="备注")
    store_id: Optional[int] = Field(None, description="所属门店ID")


class PriceRecordBatchCreate(BaseModel):
    """批量创建价格记录请求"""
    items: List[PriceRecordCreate]
    store_id: Optional[int] = Field(None, description="所属门店ID")


class PriceRecordResponse(BaseModel):
    """价格记录响应"""
    id: int
    product_id: int
    product_name: str = ""
    price: float
    record_date: date
    note: Optional[str]
    
    class Config:
        from_attributes = True


class PredictionResponse(BaseModel):
    """价格预测响应"""
    product_id: int
    product_name: str
    current_price: Optional[float] = None
    predicted_price: Optional[float] = None
    confidence_score: Optional[float] = None
    trend: Optional[str] = None
    volatility: Optional[str] = None
    price_diff: Optional[float] = None  # 预测价 - 当前价
    price_diff_percent: Optional[float] = None  # 涨跌幅百分比
    suggestion: Optional[str] = None  # 建议操作
    history_prices: List[dict] = []  # 历史价格数据
    data_points: int = 0  # 数据点数量
    daily_change_pct: Optional[float] = None  # 日均变动率
    buy_score: Optional[int] = None  # 进货评分 (0-100)
    message: Optional[str] = None  # 提示信息（如数据不足）
    # 深度指标
    support_price: Optional[float] = None
    resistance_price: Optional[float] = None
    strength_index: Optional[float] = None
    risk_level: Optional[str] = None
    avg_price: Optional[float] = None

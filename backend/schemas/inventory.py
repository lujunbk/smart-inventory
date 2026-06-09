"""
库存相关的请求/响应模型
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List


class PurchaseCreate(BaseModel):
    """创建进货记录请求"""
    product_id: int = Field(..., description="商品ID")
    purchase_price: float = Field(..., gt=0, description="进货单价")
    quantity: int = Field(..., ge=0, description="进货数量")
    status: str = Field("completed", description="状态 (completed/pending)")
    store_id: Optional[int] = Field(None, description="所属门店ID")
    note: Optional[str] = Field(None, description="备注")


class PurchaseOrderItem(BaseModel):
    """进货订单商品项"""
    product_id: int = Field(..., description="商品ID")
    purchase_price: float = Field(..., gt=0, description="进货单价")
    quantity: int = Field(..., ge=0, description="进货数量")


class PurchaseOrderCreate(BaseModel):
    """创建进货订单请求（批量）"""
    items: List[PurchaseOrderItem] = Field(..., min_length=1, description="商品列表")
    status: str = Field("completed", description="状态 (completed/pending)")
    store_id: Optional[int] = Field(None, description="所属门店ID")
    note: Optional[str] = Field(None, description="订单备注")


class PurchaseResponse(BaseModel):
    """进货记录响应"""
    id: int
    product_id: int
    product_name: str = ""
    product_code: str = ""
    purchase_price: float
    quantity: int
    predicted_price: Optional[float]
    predicted_profit: Optional[float]
    remaining_quantity: int
    status: str
    purchase_date: datetime
    store_id: Optional[int] = None
    store_name: Optional[str] = None
    note: Optional[str] = None
    
    class Config:
        from_attributes = True


class PurchaseListResponse(BaseModel):
    """进货记录列表响应"""
    items: List[PurchaseResponse]
    total: int
    page: int
    page_size: int
    total_amount: float = 0.0  # 总金额


class RecycleCreate(BaseModel):
    """创建回收记录请求"""
    product_id: int = Field(..., description="商品ID")
    recycle_price: float = Field(..., gt=0, description="回收单价")
    quantity: int = Field(..., gt=0, description="回收数量")
    store_id: Optional[int] = Field(None, description="所属门店ID")
    note: Optional[str] = Field(None, description="备注")


class RecycleOrderItem(BaseModel):
    """回收订单商品项"""
    product_id: int = Field(..., description="商品ID")
    recycle_price: float = Field(..., gt=0, description="回收单价")
    quantity: int = Field(..., gt=0, description="回收数量")


class RecycleOrderCreate(BaseModel):
    """创建回收订单请求（批量）"""
    items: List[RecycleOrderItem] = Field(..., min_length=1, description="商品列表")
    store_id: Optional[int] = Field(None, description="所属门店ID")
    note: Optional[str] = Field(None, description="订单备注")


class RecycleOrderUpdate(BaseModel):
    """更新回收订单请求"""
    items: List[RecycleOrderItem] = Field(..., min_length=1, description="商品列表")
    store_id: Optional[int] = Field(None, description="所属门店ID")
    note: Optional[str] = Field(None, description="订单备注")


class RecycleResponse(BaseModel):
    """回收记录响应"""
    id: int
    product_id: int
    product_name: str = ""
    product_code: str = ""
    recycle_price: float
    quantity: int
    cost_price: float
    actual_profit: float
    recycle_date: datetime
    store_id: Optional[int] = None
    store_name: Optional[str] = None
    note: Optional[str] = None
    
    class Config:
        from_attributes = True


class InventoryOverview(BaseModel):
    """库存总览"""
    sku_count: int = Field(..., description="有库存品种数")
    total_quantity: int = Field(..., description="剩余商品总数量")
    total_profit_30d: float = Field(..., description="近30日总收益")
    total_stock_value: float = Field(..., description="总库存价值")
    total_market_value: float = Field(0.0, description="总库存当前市值")
    total_predicted_value: float = Field(0.0, description="总库存预测价值")
    total_current_profit: float = Field(0.0, description="当前库存总估盈亏")


class InventoryAdjustCreate(BaseModel):
    """库存调整请求"""
    product_id: int = Field(..., description="商品ID")
    adjust_type: str = Field(..., pattern="^(add|subtract|set)$", description="调整类型")
    quantity: int = Field(..., ge=0, description="调整数量")
    reason: str = Field(..., max_length=50, description="调整原因")
    store_id: Optional[int] = Field(None, description="所属门店ID")
    price: Optional[float] = Field(None, description="价格 (仅进货/销售时使用)")
    note: Optional[str] = Field(None, description="备注")

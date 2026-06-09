"""
商品相关的请求/响应模型
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List


class CategoryCreate(BaseModel):
    """创建分类请求"""
    name: str = Field(..., max_length=100, description="分类名称")
    parent_id: Optional[int] = Field(None, description="父分类ID")
    description: Optional[str] = Field(None, description="分类描述")
    store_id: Optional[int] = Field(None, description="门店ID")


class CategoryResponse(BaseModel):
    """分类响应"""
    id: int
    name: str
    parent_id: Optional[int]
    description: Optional[str]
    store_id: Optional[int]
    # 统计信息
    product_count: int = 0         # 商品种类数 (SKU)
    total_quantity: int = 0        # 总库存件数
    stock_value_current: float = 0.0  # 库存价值 (当前价格 * 数量)
    avg_current_price: float = 0.0   # 商单价值 (当前价格平均)
    stock_value_predicted: float = 0.0 # 预测库存价值 (预测价格 * 数量)
    avg_predicted_price: float = 0.0   # 预测商单价格 (预测价格平均)
    
    class Config:
        from_attributes = True


class ProductCreate(BaseModel):
    """创建商品请求"""
    code: str = Field(..., max_length=50, description="商品编号")
    name: str = Field(..., max_length=200, description="商品名称")
    alias: Optional[str] = Field(None, max_length=200, description="商品别名")
    category_id: Optional[int] = Field(None, description="分类ID")
    selling_price: Optional[float] = Field(None, description="销售价格")
    pack_code: Optional[str] = Field(None, max_length=50, description="包条码")
    pack_price: Optional[float] = Field(None, description="包价格")
    description: Optional[str] = Field(None, description="商品描述")


class ProductUpdate(BaseModel):
    """更新商品请求"""
    name: Optional[str] = Field(None, max_length=200, description="商品名称")
    alias: Optional[str] = Field(None, max_length=200, description="商品别名")
    category_id: Optional[int] = Field(None, description="分类ID")
    status: Optional[int] = Field(None, description="状态")
    selling_price: Optional[float] = Field(None, description="销售价格")
    pack_code: Optional[str] = Field(None, max_length=50, description="包条码")
    pack_price: Optional[float] = Field(None, description="包价格")
    description: Optional[str] = Field(None, description="商品描述")


class ProductResponse(BaseModel):
    """商品响应"""
    id: int
    code: str
    name: str
    alias: Optional[str]
    category_id: Optional[int]
    category_name: Optional[str] = None
    status: int
    selling_price: Optional[float] = None
    pack_code: Optional[str] = None
    pack_price: Optional[float] = None
    description: Optional[str] = None
    create_time: Optional[datetime] = None
    update_time: Optional[datetime] = None
    store_selling_price: Optional[float] = None
    # 库存信息
    stock_quantity: int = 0
    stock_value: float = 0.0
    # 预测信息
    current_price: Optional[float] = None
    predicted_price: Optional[float] = None
    stock_value_current: float = 0.0   # 库存价值 (当前行情 * 数量)
    stock_value_predicted: float = 0.0 # 预测库存价值 (预测价 * 数量)
    trend: Optional[str] = None
    confidence_score: Optional[float] = None
    daily_change_pct: Optional[float] = None
    
    class Config:
        from_attributes = True


class ProductListResponse(BaseModel):
    """商品列表响应"""
    items: List[ProductResponse]
    total: int
    page: int
    page_size: int

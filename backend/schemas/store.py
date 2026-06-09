"""
门店相关的请求/响应模型
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List

class UserBasicInfo(BaseModel):
    """用户基本信息"""
    id: int
    username: str
    
    class Config:
        from_attributes = True

class StoreCreate(BaseModel):
    """创建门店请求"""
    name: str = Field(..., max_length=100, description="门店名称")
    code: Optional[str] = Field(None, max_length=50, description="门店编号")
    address: Optional[str] = Field(None, max_length=255, description="地址")
    contact: Optional[str] = Field(None, max_length=50, description="联系人")
    phone: Optional[str] = Field(None, max_length=20, description="联系电话")
    is_default: bool = Field(False, description="是否默认门店")
    manager_ids: Optional[List[int]] = Field(None, description="管理员ID列表")

class StoreUpdate(BaseModel):
    """更新门店请求"""
    name: Optional[str] = Field(None, max_length=100)
    address: Optional[str] = Field(None, max_length=255)
    contact: Optional[str] = Field(None, max_length=50)
    phone: Optional[str] = Field(None, max_length=20)
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None
    manager_ids: Optional[List[int]] = None

class StoreResponse(BaseModel):
    """门店响应"""
    id: int
    name: str
    code: Optional[str]
    address: Optional[str]
    contact: Optional[str]
    phone: Optional[str]
    is_active: bool
    is_default: bool
    create_time: datetime
    managers: List["UserBasicInfo"] = []
    
    class Config:
        from_attributes = True

class StoreProductPriceSet(BaseModel):
    """设置门店商品售价请求"""
    store_id: int
    product_id: int
    selling_price: float

class StoreProductPriceResponse(BaseModel):
    """门店商品售价响应"""
    id: int
    store_id: int
    product_id: int
    selling_price: float
    update_time: datetime

    class Config:
        from_attributes = True

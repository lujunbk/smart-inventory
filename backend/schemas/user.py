"""
用户相关的请求/响应模型
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List


class UserCreate(BaseModel):
    """用户注册请求"""
    username: str = Field(..., min_length=3, max_length=50, description="用户名")
    password: str = Field(..., min_length=6, max_length=100, description="密码")


class UserLogin(BaseModel):
    """用户登录请求"""
    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")


class UserUpdate(BaseModel):
    """用户更新请求"""
    username: Optional[str] = None
    role: Optional[str] = None
    status: Optional[int] = None
    note: Optional[str] = None
    password: Optional[str] = None


class StoreBasicInfo(BaseModel):
    """门店基本信息"""
    id: int
    name: str
    
    class Config:
        from_attributes = True


class UserResponse(BaseModel):
    """用户响应"""
    id: int
    username: str
    role: str
    status: int
    note: Optional[str] = None
    create_time: datetime
    managed_stores: List[StoreBasicInfo] = []
    
    class Config:
        from_attributes = True


class Token(BaseModel):
    """JWT Token 响应"""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

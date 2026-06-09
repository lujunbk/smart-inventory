"""
Pydantic Schema 包初始化
导出所有请求/响应模型
"""

from schemas.user import (
    UserCreate,
    UserLogin,
    UserResponse,
    Token,
)
from schemas.product import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductListResponse,
    CategoryCreate,
    CategoryResponse,
)
from schemas.inventory import (
    PurchaseCreate,
    PurchaseResponse,
    PurchaseListResponse,
    RecycleCreate,
    RecycleResponse,
    InventoryOverview,
    InventoryAdjustCreate,
)
from schemas.price import (
    PriceRecordCreate,
    PriceRecordResponse,
    PredictionResponse,
)

__all__ = [
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "Token",
    "ProductCreate",
    "ProductUpdate",
    "ProductResponse",
    "ProductListResponse",
    "CategoryCreate",
    "CategoryResponse",
    "PurchaseCreate",
    "PurchaseResponse",
    "PurchaseListResponse",
    "RecycleCreate",
    "RecycleResponse",
    "InventoryOverview",
    "InventoryAdjustCreate",
    "PriceRecordCreate",
    "PriceRecordResponse",
    "PredictionResponse",
]

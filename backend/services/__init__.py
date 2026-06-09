"""
服务层包初始化
"""

from services.auth import AuthService
from services.product import ProductService
from services.inventory import InventoryService
from services.prediction import PredictionService

__all__ = [
    "AuthService",
    "ProductService",
    "InventoryService",
    "PredictionService",
]

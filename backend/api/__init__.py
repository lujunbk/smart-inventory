"""
API 路由模块
"""

from api.auth import router as auth_router
from api.products import router as products_router
from api.categories import router as categories_router
from api.purchases import router as purchases_router
from api.recycles import router as recycles_router
from api.inventory import router as inventory_router
from api.prices import router as prices_router
from api.stores import router as stores_router

__all__ = [
    "auth_router",
    "products_router",
    "categories_router",
    "purchases_router",
    "recycles_router",
    "inventory_router",
    "prices_router",
    "stores_router",
]

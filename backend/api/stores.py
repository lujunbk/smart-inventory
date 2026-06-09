from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from database import get_db
from api.auth import get_current_user
from schemas.store import StoreCreate, StoreUpdate, StoreResponse, StoreProductPriceSet, StoreProductPriceResponse
from services.store import StoreService

router = APIRouter(prefix="/api/stores", tags=["门店管理"])

@router.get("", response_model=List[StoreResponse])
def get_stores(
    include_inactive: bool = False,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取有权访问的门店列表"""
    return StoreService.get_stores(db, current_user, include_inactive)

@router.post("", response_model=StoreResponse)
def create_store(
    store_data: StoreCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """创建新门店"""
    if current_user.role != "super_admin":
        raise HTTPException(status_code=403, detail="只有超级管理员可以创建门店")
    return StoreService.create_store(db, store_data)

@router.put("/{store_id}", response_model=StoreResponse)
def update_store(
    store_id: int,
    store_data: StoreUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """更新门店信息"""
    if current_user.role != "super_admin":
        raise HTTPException(status_code=403, detail="只有超级管理员可以修改门店基本信息")
        
    store = StoreService.update_store(db, store_id, store_data)
    if not store:
        raise HTTPException(status_code=404, detail="门店不存在")
    return store

@router.post("/prices", response_model=StoreProductPriceResponse)
def set_store_product_price(
    price_data: StoreProductPriceSet,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """设置门店特定的商品售价"""
    if not StoreService.check_store_access(db, current_user, price_data.store_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="您没有此门店的价格管理权限"
        )
    return StoreService.set_product_price(db, price_data)

@router.get("/{store_id}/prices/{product_id}")
def get_store_product_price(
    store_id: int,
    product_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取门店特定商品售价"""
    price = StoreService.get_product_price(db, store_id, product_id)
    return {"store_id": store_id, "product_id": product_id, "selling_price": price}

"""
库存管理 API 路由
"""

from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from schemas.inventory import InventoryOverview, InventoryAdjustCreate
from services.inventory import InventoryService
from services.product import ProductService
from services.store import StoreService
from api.auth import get_current_user

router = APIRouter(prefix="/api/inventory", tags=["库存管理"])


@router.get("/overview", response_model=InventoryOverview, summary="获取库存总览")
def get_inventory_overview(
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    获取库存总览
    """
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id is not None:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            # 默认统计自己管理的门店
            return InventoryService.get_inventory_overview_multi(db, store_ids=managed_ids)
            
    return InventoryService.get_inventory_overview(db, store_id=store_id)


@router.get("/list", summary="获取库存列表")
def get_inventory_list(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词(品名/编码)"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取库存列表（按商品分组）"""
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id is not None:
            if store_id not in managed_ids:
                 raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            # 这里的服务层暂不支持多门店列表，我们返回第一个门店或报错。
            # 为了简化，如果没有指定，默认取第一个管理的门店
            store_id = managed_ids[0] if managed_ids else -1
            
    inventory_list, total = InventoryService.get_inventory_list(
        db, page, page_size, search=search, store_id=store_id
    )
    
    return {
        "items": inventory_list,
        "total": total,
        "page": page,
        "page_size": page_size
    }
@router.get("/replenish", summary="获取补货建议列表")
def get_replenish_list(
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取所有商品及当前库存状态，用于辅助订货"""
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            store_id = managed_ids[0] if managed_ids else None
            
    return InventoryService.get_replenish_list(db, store_id=store_id)


@router.post("/adjust", summary="手动调整库存")
def adjust_inventory(
    adjust_data: InventoryAdjustCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    手动调整库存
    
    调整类型：
    - add: 增加
    - subtract: 减少
    - set: 设置为指定值
    """
    # 权限检查
    if not StoreService.check_store_access(db, current_user, adjust_data.store_id):
         raise HTTPException(status_code=403, detail="您没有该门店的操作权限")

    success, message = InventoryService.adjust_inventory(
        db, adjust_data, current_user.username
    )
    
    if not success:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    return {"message": message}


@router.get("/adjust-history", summary="获取调整历史")
def get_adjustment_history(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    product_id: Optional[int] = Query(None, description="商品ID"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取库存调整历史"""
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id:
            if store_id not in managed_ids:
                 raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            # 默认取第一个管理的门店
            store_id = managed_ids[0] if managed_ids else -1

    adjustments, total = InventoryService.get_adjustment_history(
        db, page, page_size, product_id, store_id=store_id
    )
    
    items = []
    for adj in adjustments:
        items.append({
            "id": adj.id,
            "product_id": adj.product_id,
            "adjust_type": adj.adjust_type.value,
            "quantity": adj.quantity,
            "reason": adj.reason,
            "note": adj.note,
            "operator": adj.operator,
            "create_time": adj.create_time
        })
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    }
@router.get("/stats/{product_id}", summary="获取商品数据报表")
def get_product_stats(
    product_id: int,
    days: int = Query(30, ge=7, le=365, description="分析天数"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    获取单个商品的数据报表
    返回指定天数内的：
    - 进货总数/金额/均价
    - 回收总数/金额/利润/均价
    - 每日利润趋势图表数据
    """
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            # 默认统计自己管理的门店
            store_id = managed_ids[0] if managed_ids else -1
            
    return InventoryService.get_product_stats(db, product_id, days=days, store_id=store_id, start_date=start_date, end_date=end_date)

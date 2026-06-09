"""
回收管理 API 路由
"""

from typing import Optional
from datetime import datetime
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, case, distinct

from database import get_db
from models.inventory import Recycle
from services.inventory import InventoryService
from services.product import ProductService
from services.store import StoreService
from api.auth import get_current_user
from schemas.inventory import RecycleCreate, RecycleResponse, RecycleOrderCreate, RecycleOrderUpdate


router = APIRouter(prefix="/api/recycles", tags=["回收管理"])


@router.put("/orders/{order_id}", summary="修改回收订单")
def update_recycle_order(
    order_id: str,
    order_data: RecycleOrderUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    修改回收订单
    逻辑：撤销旧记录（恢复库存） -> 删除旧记录 -> 创建新记录
    """
    if order_id.startswith("single_"):
        record_id = int(order_id.replace("single_", ""))
        recycles = db.query(Recycle).filter(Recycle.id == record_id).all()
    else:
        recycles = db.query(Recycle).filter(Recycle.order_id == order_id).all()
    
    if not recycles:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="订单不存在"
        )
    
    # 权限检查
    if not StoreService.check_store_access(db, current_user, recycles[0].store_id):
        raise HTTPException(status_code=403, detail="您无权修改此门店的订单")
        
    # 1. 撤销旧记录并恢复库存
    for r in recycles:
        success, msg = InventoryService.delete_recycle(db, r.id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"撤销旧记录失败: {msg}"
            )
    
    # 2. 创建新记录 (重用创建逻辑，但可以保持原 order_id)
    results = []
    errors = []
    total_profit = 0.0
    
    for idx, item in enumerate(order_data.items):
        try:
            recycle_data = RecycleCreate(
                product_id=item.product_id,
                recycle_price=item.recycle_price,
                quantity=item.quantity,
                store_id=recycles[0].store_id, # 继承原门店 ID
                note=order_data.note
            )
            recycle, error = InventoryService.create_recycle(db, recycle_data)
            
            if error:
                errors.append(f"第{idx + 1}项: {error}")
                continue
            
            # 保持原 order_id (如果是批量订单的话)
            if not order_id.startswith("single_"):
                recycle.order_id = order_id
                db.commit()
            
            total_profit += float(recycle.actual_profit)
            results.append(recycle.id)
        except Exception as e:
            errors.append(f"第{idx + 1}项: {str(e)}")
    
    if errors:
        # 如果部分成功部分失败，这里可能需要事务回滚，但由于之前的 delete 已经提交，
        # 最好的办法是让用户知道哪些失败了。
        # 严格来说这里应该用事务包裹。
        db.commit()

    return {
        "order_id": order_id,
        "success_count": len(results),
        "errors": errors,
        "message": f"订单 {order_id} 已更新" + (f"，但有 {len(errors)} 项失败" if errors else "")
    }


@router.get("/stats", summary="获取回收统计信息")
def get_recycle_stats(
    year: Optional[int] = Query(None, description="年份"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取回收统计信息：总收益、总额、种类、数量"""
    if current_user.role != "super_admin":
        from services.store import StoreService
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            # 统计所有管理的门店
            if not managed_ids:
                 return {
                    "total_profit": 0,
                    "total_amount": 0,
                    "sku_count": 0,
                    "total_qty": 0
                }
            store_ids = managed_ids
            
    # 基础查询
    query = db.query(
        func.sum(Recycle.actual_profit).label("total_profit"),
        func.sum(Recycle.recycle_price * Recycle.quantity).label("total_amount"),
        func.count(distinct(Recycle.product_id)).label("sku_count"),
        func.sum(Recycle.quantity).label("total_qty")
    )
    
    if year:
        from sqlalchemy import extract
        query = query.filter(extract('year', Recycle.recycle_date) == year)
    
    # 门店过滤
    if store_id:
        query = query.filter(Recycle.store_id == store_id)
    elif current_user.role != "super_admin":
        query = query.filter(Recycle.store_id.in_(managed_ids))
        
    stats = query.first()
    
    return {
        "total_profit": float(stats.total_profit or 0),
        "total_amount": float(stats.total_amount or 0),
        "sku_count": int(stats.sku_count or 0),
        "total_qty": int(stats.total_qty or 0)
    }


@router.get("/orders", summary="获取回收订单列表")
def get_recycle_orders(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    product_id: Optional[int] = Query(None, description="商品ID筛选"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    获取回收订单列表
    将同一 order_id 的回收记录合并为一个订单展示
    """
    from sqlalchemy import String, cast, literal
    effective_order_id = case(
        (Recycle.order_id.isnot(None), Recycle.order_id),
        else_=func.concat(literal("single_"), cast(Recycle.id, String))
    )
    
    # 基础查询
    query = db.query(
        effective_order_id.label("order_id"),
        func.count(Recycle.id).label("item_count"),
        func.sum(Recycle.quantity).label("total_quantity"),
        func.sum(Recycle.recycle_price * Recycle.quantity).label("total_amount"),
        func.sum(Recycle.actual_profit).label("total_profit"),
        func.min(Recycle.recycle_date).label("recycle_date"),
        func.max(Recycle.note).label("note")
    )
    
    # 权限过滤：如果是普通用户，必须限制在有权访问的门店
    if current_user.role != "super_admin":
        from services.store import StoreService
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
            query = query.filter(Recycle.store_id == store_id)
        else:
            # 默认只看自己管理的门店
            query = query.filter(Recycle.store_id.in_(managed_ids))
    elif store_id:
        query = query.filter(Recycle.store_id == store_id)
    
    query = query.group_by(effective_order_id)
    
    # 总数
    total = query.count()
    
    # 计算总收益和总金额
    total_profit_all = 0
    total_amount_all = 0
    # 注意：此处应该优化为数据库聚合，但为了保持逻辑一致性，先这样处理
    # 如果数据量大，应该单独写一条 sql 查询总和
    
    # 分页
    orders = query.order_by(func.min(Recycle.recycle_date).desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    
    result = []
    for order in orders:
        # 获取订单中的第一个商品名称作为摘要
        if str(order.order_id).startswith("single_"):
            record_id = int(str(order.order_id).replace("single_", ""))
            first_recycle = db.query(Recycle).filter(Recycle.id == record_id).first()
        else:
            first_recycle = db.query(Recycle).filter(Recycle.order_id == order.order_id).first()
        
        first_product_name = ""
        if first_recycle:
            product = ProductService.get_product_by_id(db, first_recycle.product_id)
            first_product_name = product.name if product else ""
        
        result.append({
            "order_id": order.order_id,
            "item_count": order.item_count,
            "total_quantity": order.total_quantity,
            "total_amount": float(order.total_amount or 0),
            "total_profit": float(order.total_profit or 0),
            "recycle_date": order.recycle_date.isoformat() if order.recycle_date else None,
            "note": order.note,
            "first_product_name": first_product_name
        })
    
    return {
        "items": result,
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.get("/orders/{order_id}", summary="获取订单详情")
def get_order_detail(
    order_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取指定订单的所有商品明细"""
    if order_id.startswith("single_"):
        record_id = int(order_id.replace("single_", ""))
        recycles = db.query(Recycle).filter(Recycle.id == record_id).all()
    else:
        recycles = db.query(Recycle).filter(
            Recycle.order_id == order_id
        ).order_by(Recycle.id.asc()).all()
    
    if not recycles:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="订单不存在"
        )
    
    items = []
    total_amount = 0
    total_quantity = 0
    total_profit = 0
    
    for r in recycles:
        product = ProductService.get_product_by_id(db, r.product_id)
        subtotal = float(r.recycle_price) * r.quantity
        total_amount += subtotal
        total_quantity += r.quantity
        profit = float(r.actual_profit)
        total_profit += profit
        
        items.append({
            "id": r.id,
            "product_id": r.product_id,
            "product_name": product.name if product else "",
            "product_code": product.code if product else "",
            "recycle_price": float(r.recycle_price),
            "quantity": r.quantity,
            "subtotal": subtotal,
            "cost_price": float(r.cost_price),
            "actual_profit": profit
        })
    
    return {
        "order_id": order_id,
        "items": items,
        "total_amount": total_amount,
        "total_quantity": total_quantity,
        "total_profit": total_profit,
        "item_count": len(items),
        "recycle_date": recycles[0].recycle_date.isoformat() if recycles else None,
        "note": recycles[0].note if recycles else None
    }


@router.get("", summary="获取回收记录列表")
def get_recycles(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    product_id: Optional[int] = Query(None, description="商品ID"),
    days: Optional[int] = Query(None, description="近几天记录"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    store_id: Optional[int] = Query(None, description="门店ID"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取回收记录列表（原始明细）"""
    if days and not start_date:
        from datetime import timedelta
        start_date = datetime.now() - timedelta(days=days)

    recycles, total = InventoryService.get_recycles(
        db, 
        page=page, 
        page_size=page_size, 
        product_id=product_id, 
        store_id=store_id,
        start_date=start_date, 
        end_date=end_date
    )
    
    items = []
    for r in recycles:
        product = ProductService.get_product_by_id(db, r.product_id)
        items.append(RecycleResponse(
            id=r.id,
            product_id=r.product_id,
            product_name=product.name if product else "",
            product_code=product.code if product else "",
            recycle_price=float(r.recycle_price),
            quantity=r.quantity,
            cost_price=float(r.cost_price),
            actual_profit=float(r.actual_profit),
            recycle_date=r.recycle_date,
            store_id=r.store_id,
            note=r.note
        ))
    
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    }


@router.post("", response_model=RecycleResponse, summary="创建单条回收记录")
def create_recycle(
    recycle_data: RecycleCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """创建单条回收记录"""
    # 权限与门店 ID 修正
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if not recycle_data.store_id:
            if managed_ids:
                recycle_data.store_id = managed_ids[0]
            else:
                raise HTTPException(status_code=403, detail="您没有分配任何门店，无法创建回收记录")
        elif recycle_data.store_id not in managed_ids:
            raise HTTPException(status_code=403, detail="您无权在此门店创建回收记录")
    elif not recycle_data.store_id:
        # 超级管理员若未指定门店，尝试寻找默认门店
        from models.store import Store
        default_store = db.query(Store).filter(Store.is_default == True).first()
        if default_store:
            recycle_data.store_id = default_store.id

    # 检查商品
    product = ProductService.get_product_by_id(db, recycle_data.product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="商品不存在"
        )
    
    recycle, error = InventoryService.create_recycle(db, recycle_data)
    
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error
        )
    
    return RecycleResponse(
        id=recycle.id,
        product_id=recycle.product_id,
        product_name=product.name,
        product_code=product.code,
        recycle_price=float(recycle.recycle_price),
        quantity=recycle.quantity,
        cost_price=float(recycle.cost_price),
        actual_profit=float(recycle.actual_profit),
        recycle_date=recycle.recycle_date,
        store_id=recycle.store_id,
        note=recycle.note
    )


@router.post("/batch", summary="批量创建回收记录")
def create_recycle_batch(
    order_data: RecycleOrderCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    创建回收订单（批量添加多个商品）
    生成唯一 order_id 将同一订单的记录关联起来
    """
    # 权限与门店 ID 修正
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if not order_data.store_id:
            if managed_ids:
                order_data.store_id = managed_ids[0]
            else:
                raise HTTPException(status_code=403, detail="您没有分配任何门店，无法创建回收订单")
        elif order_data.store_id not in managed_ids:
            raise HTTPException(status_code=403, detail="您无权在此门店创建回收订单")
    elif not order_data.store_id:
        # 超级管理员若未指定门店，尝试寻找默认门店
        from models.store import Store
        default_store = db.query(Store).filter(Store.is_default == True).first()
        if default_store:
            order_data.store_id = default_store.id
    from schemas.inventory import RecycleCreate
    
    # 生成唯一订单号
    order_id = f"RO-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    
    results = []
    errors = []
    total_profit = 0.0
    
    for idx, item in enumerate(order_data.items):
        product = ProductService.get_product_by_id(db, item.product_id)
        if not product:
            errors.append(f"第{idx + 1}项: 商品ID {item.product_id} 不存在")
            continue
        
        try:
            recycle_data = RecycleCreate(
                product_id=item.product_id,
                recycle_price=item.recycle_price,
                quantity=item.quantity,
                store_id=order_data.store_id,
                note=order_data.note
            )
            recycle, error = InventoryService.create_recycle(db, recycle_data)
            
            if error:
                errors.append(f"第{idx + 1}项: {error}")
                continue
            
            # 更新 order_id
            recycle.order_id = order_id
            db.commit()
            
            total_profit += float(recycle.actual_profit)
            results.append({
                "id": recycle.id,
                "product_id": recycle.product_id,
                "product_name": product.name,
                "quantity": recycle.quantity,
                "recycle_price": float(recycle.recycle_price),
                "actual_profit": float(recycle.actual_profit)
            })
        except Exception as e:
            errors.append(f"第{idx + 1}项: {str(e)}")
    
    return {
        "order_id": order_id,
        "success_count": len(results),
        "items": results,
        "errors": errors,
        "total_profit": total_profit,
        "message": f"成功创建订单 {order_id}，包含 {len(results)} 件商品" + (f"，{len(errors)} 条失败" if errors else "")
    }

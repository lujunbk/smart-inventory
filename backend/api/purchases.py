"""
进货管理 API 路由
"""

from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, case, distinct, String, cast, literal, and_, or_
import pandas as pd
import re
from io import BytesIO

from database import get_db
from models.inventory import Purchase
from models.product import Product
from schemas.inventory import PurchaseCreate, PurchaseResponse, PurchaseListResponse, PurchaseOrderCreate
from services.inventory import InventoryService
from services.product import ProductService
from services.prediction import PredictionService
from api.auth import get_current_user
from services.store import StoreService

router = APIRouter(prefix="/api/purchases", tags=["进货管理"])


@router.get("/stats", summary="获取进货统计")
def get_purchase_stats(
    year: Optional[int] = Query(None, description="年份"),
    status: str = Query("completed", description="订单状态"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取进货统计信息：总支出、SKU种类、总件数、预估利润"""
    query = db.query(
        func.sum(Purchase.purchase_price * Purchase.quantity).label("total_cost"),
        func.count(distinct(Purchase.product_id)).label("sku_count"),
        func.sum(Purchase.quantity).label("total_qty"),
        func.sum(Purchase.predicted_profit).label("est_profit")
    ).filter(Purchase.status == status)
    
    if year:
        from sqlalchemy import extract
        query = query.filter(extract('year', Purchase.purchase_date) == year)

    if current_user.role != "super_admin":
        from services.store import StoreService
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
            query = query.filter(Purchase.store_id == store_id)
        else:
            # 统计所有管理的门店
            if not managed_ids:
                 return {
                    "total_cost": 0,
                    "sku_count": 0,
                    "total_qty": 0,
                    "est_profit": 0
                }
            query = query.filter(Purchase.store_id.in_(managed_ids))
    elif store_id:
        query = query.filter(Purchase.store_id == store_id)
        
    stats = query.first()
    
    return {
        "total_cost": float(stats.total_cost or 0),
        "sku_count": int(stats.sku_count or 0),
        "total_qty": int(stats.total_qty or 0),
        "est_profit": float(stats.est_profit or 0)
    }


@router.get("/orders", summary="获取进货订单列表")
def get_purchase_orders(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    product_id: Optional[int] = Query(None, description="商品ID筛选"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    status: str = Query("completed", description="订单状态 (completed/pending/cancelled)"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    获取进货订单列表
    将同一 order_id 的进货记录合并为一个订单展示
    没有 order_id 的旧记录，每条视为独立订单
    """
    try:
        # 为没有 order_id 的旧记录生成虚拟 order_id
        # 移除 case 的列表封装，改用元组传参；使用 literal + cast 替代 undefined func.concat
        effective_order_id = case(
            (and_(Purchase.order_id.isnot(None), Purchase.order_id != ""), Purchase.order_id),
            else_=func.concat(literal("single_"), cast(Purchase.id, String))
        ).label("order_id")
        
        # 基础查询
        query = db.query(
            effective_order_id,
            func.count(Purchase.id).label("item_count"),
            func.sum(Purchase.quantity).label("total_quantity"),
            func.sum(Purchase.purchase_price * Purchase.quantity).label("total_amount"),
            func.min(Purchase.purchase_date).label("purchase_date"),
            func.max(Purchase.note).label("note")
        )
        
        # 权限过滤：如果是普通用户，必须限制在有权访问的门店
        if current_user.role != "super_admin":
            managed_stores = StoreService.get_stores(db, current_user)
            managed_ids = [s.id for s in managed_stores]
            
            if store_id:
                if store_id not in managed_ids:
                    raise HTTPException(status_code=403, detail="无权访问该门店数据")
                query = query.filter(Purchase.store_id == store_id)
            else:
                # 默认只看自己管理的门店
                query = query.filter(Purchase.store_id.in_(managed_ids))
        elif store_id: # Super Admin user with store_id filter
            query = query.filter(Purchase.store_id == store_id)
            
        # 筛选条件
        if product_id is not None:
            query = query.filter(Purchase.product_id == product_id)
        if status:
            query = query.filter(Purchase.status == status)
        if start_date:
            query = query.filter(Purchase.purchase_date >= start_date)
        if end_date:
            query = query.filter(Purchase.purchase_date <= end_date)
        # The store_id filter is now handled by the permission check above, so no need for a duplicate here.
        
        query = query.group_by(effective_order_id)
        
        # 获取所有匹配的记录
        all_grouped = query.all()
        total = len(all_grouped)
        
        # 计算筛选后的总金额
        total_amount_query = db.query(func.sum(Purchase.purchase_price * Purchase.quantity))
        # Apply the same store_id filter to total_amount_query
        if current_user.role != "super_admin":
            managed_stores = StoreService.get_stores(db, current_user)
            managed_ids = [s.id for s in managed_stores]
            if store_id:
                total_amount_query = total_amount_query.filter(Purchase.store_id == store_id)
            else:
                total_amount_query = total_amount_query.filter(Purchase.store_id.in_(managed_ids))
        elif store_id:
            total_amount_query = total_amount_query.filter(Purchase.store_id == store_id)

        if product_id is not None:
            total_amount_query = total_amount_query.filter(Purchase.product_id == product_id)
        if status:
            total_amount_query = total_amount_query.filter(Purchase.status == status)
        if start_date:
            total_amount_query = total_amount_query.filter(Purchase.purchase_date >= start_date)
        if end_date:
            total_amount_query = total_amount_query.filter(Purchase.purchase_date <= end_date)
        
        total_amount_all = float(total_amount_query.scalar() or 0)
        
        # 分页查询
        paged_orders = query.order_by(func.min(Purchase.purchase_date).desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all()
        
        # --- 优化批量查询部分 ---
        order_ids = [str(row._mapping["order_id"]) for row in paged_orders]
        single_ids = []
        group_ids = []
        for oid in order_ids:
            if oid.startswith("single_"):
                try:
                    single_ids.append(int(oid.split("_")[1]))
                except:
                    pass
            else:
                group_ids.append(oid)
        
        # 批量获取所有涉及的进货项详情
        all_items_query = db.query(Purchase, Product.name, Product.selling_price).\
            outerjoin(Product, Purchase.product_id == Product.id)
            
        filters = []
        if group_ids:
            filters.append(Purchase.order_id.in_(group_ids))
        if single_ids:
            filters.append(Purchase.id.in_(single_ids))
        
        all_details = []
        if filters:
            all_details = all_items_query.filter(or_(*filters)).all()
            
        # 按 order_id / single_id 分组详情
        details_map = {}
        all_product_ids = set()
        for p, p_name, p_selling_price in all_details:
            key = p.order_id if p.order_id else f"single_{p.id}"
            if key not in details_map:
                details_map[key] = []
            details_map[key].append((p, p_name, p_selling_price))
            all_product_ids.add(p.product_id)
            
        # 批量获取预测价格信息 (使用当前筛选的 store_id，确保预测独立)
        predictions_map = PredictionService.get_predictions_batch(db, list(all_product_ids), store_id=store_id)
        # --- 优化结束 ---

        result = []
        for row in paged_orders:
            data = row._mapping
            curr_order_id = str(data["order_id"])
            
            # 从 map 中获取已查出的详情
            order_items = details_map.get(curr_order_id, [])
            
            items_preview = []
            first_product_name = ""
            total_est_profit_selling = 0.0
            total_est_profit_current = 0.0
            total_est_profit_predicted = 0.0

            for i, (p, p_name, p_selling_price) in enumerate(order_items):
                disp_name = p_name or "未知商品"
                if i == 0:
                    first_product_name = disp_name
                
                # 从批量预测 map 中获取价格
                prediction = predictions_map.get(p.product_id, {})
                sell_p = float(p_selling_price or 0.0)
                buy_p = float(p.purchase_price or 0.0)
                qty = int(p.quantity or 0)
                
                # 优先级：预测服务数据 > 商品记录中存的预测价 > 本次进货价
                curr_p = prediction.get("current_price")
                if curr_p is None:
                    curr_p = buy_p
                else:
                    curr_p = float(curr_p)
                
                pred_p = prediction.get("predicted_price")
                if pred_p is None:
                    # 如果预测服务没给，尝试取进货记录中当初保存的预测价
                    pred_p = float(p.predicted_price) if p.predicted_price else buy_p
                else:
                    pred_p = float(pred_p)

                if sell_p > 0:
                    total_est_profit_selling += (sell_p - buy_p) * qty
                total_est_profit_current += (curr_p - buy_p) * qty
                total_est_profit_predicted += (pred_p - buy_p) * qty
                
                items_preview.append({
                    "product_name": disp_name,
                    "purchase_price": buy_p,
                    "current_price": curr_p,
                    "predicted_price": pred_p,
                    "selling_price": sell_p,
                    "quantity": qty
                })
            
            # 处理日期格式兼容性
            p_date = data["purchase_date"]
            if p_date and not hasattr(p_date, 'isoformat'):
                try:
                    from dateutil import parser
                    p_date = parser.parse(str(p_date))
                except:
                    pass

            result.append({
                "order_id": curr_order_id,
                "item_count": int(data["item_count"] or 0),
                "total_quantity": int(data["total_quantity"] or 0),
                "total_amount": float(data["total_amount"] or 0),
                "purchase_date": p_date.isoformat() if hasattr(p_date, 'isoformat') else str(p_date),
                "note": data["note"],
                "first_product_name": first_product_name,
                "items": items_preview,
                "est_profit_selling": total_est_profit_selling,
                "est_profit_current": total_est_profit_current,
                "est_profit_predicted": total_est_profit_predicted
            })
            
        return {
            "items": result,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_amount": total_amount_all
        }
    except Exception as e:
        import traceback
        err_stack = traceback.format_exc()
        print(f"CRITICAL ERROR in get_purchase_orders: {err_stack}")
        raise HTTPException(
            status_code=500, 
            detail={
                "error": str(e),
                "traceback": err_stack
            }
        )


@router.get("/orders/{order_id}", summary="获取订单详情")
def get_order_detail(
    order_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取指定订单的所有商品明细"""
    # Find any purchase record associated with this order_id to get store_id
    order_record = db.query(Purchase).filter(
        or_(Purchase.order_id == order_id, cast(Purchase.id, String) == order_id.replace("single_", ""))
    ).first()

    if not order_record:
        raise HTTPException(status_code=404, detail="订单不存在")
        
    # 权限检查
    if not StoreService.check_store_access(db, current_user, order_record.store_id):
        raise HTTPException(status_code=403, detail="您无权查看此门店的订单")

    # Proceed with fetching all purchases for the order
    if order_id.startswith("single_"):
        record_id = int(order_id.replace("single_", ""))
        purchases = db.query(Purchase).filter(Purchase.id == record_id).all()
    else:
        purchases = db.query(Purchase).filter(
            Purchase.order_id == order_id
        ).order_by(Purchase.id.asc()).all()
    
    if not purchases: # This check might be redundant if order_record was found, but good for safety
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="订单不存在"
        )
    
    items = []
    total_amount = 0
    total_quantity = 0
    
    for p in purchases:
        product = ProductService.get_product_by_id(db, p.product_id)
        subtotal = float(p.purchase_price) * p.quantity
        total_amount += subtotal
        total_quantity += p.quantity
        
        stock_quantity, _ = ProductService.get_product_stock(db, p.product_id, store_id=p.store_id)
        current_stock = stock_quantity
        
        prediction = PredictionService.get_prediction(db, p.product_id, store_id=p.store_id)
        
        buy_p = float(p.purchase_price)
        # 优先级：动态预测 > 记录保存的预测 > 进货价
        current_price = prediction.get("current_price") or buy_p
        
        # 预测价：API实时预测 > 之前保存的预测 > 进货价
        predicted_price = prediction.get("predicted_price") or (float(p.predicted_price) if p.predicted_price else buy_p)
        
        current_price = float(current_price)
        predicted_price = float(predicted_price)
        
        items.append({
            "id": p.id,
            "product_id": p.product_id,
            "product_name": product.name if product else "",
            "product_code": product.code if product else "",
            "purchase_price": buy_p,
            "quantity": p.quantity,
            "subtotal": subtotal,
            "predicted_price": predicted_price,
            "predicted_profit": float(p.predicted_profit) if p.predicted_profit else (predicted_price - buy_p) * p.quantity,
            "remaining_quantity": p.remaining_quantity,
            "current_stock": current_stock,
            "current_price": current_price,
            "selling_price": float(product.selling_price) if product and product.selling_price else None
        })
    
    est_profit_selling = 0.0
    est_profit_current = 0.0
    est_profit_predicted = 0.0
    
    for item in items:
        # 使用 item 中的数据进行统计，避免重复计算
        qty = item["quantity"]
        buy_p = item["purchase_price"]
        sell_p = item["selling_price"] or 0.0
        curr_p = item["current_price"] or 0.0
        pred_p = item["predicted_price"] or 0.0
        
        if sell_p > 0:
            est_profit_selling += (sell_p - buy_p) * qty
        est_profit_current += (curr_p - buy_p) * qty
        est_profit_predicted += (pred_p - buy_p) * qty

    return {
        "order_id": order_id,
        "status": purchases[0].status if purchases else "completed",
        "items": items,
        "total_amount": total_amount,
        "total_quantity": total_quantity,
        "item_count": len(items),
        "purchase_date": purchases[0].purchase_date.isoformat() if purchases else None,
        "note": purchases[0].note if purchases else None,
        "est_profit_selling": est_profit_selling,
        "est_profit_current": est_profit_current,
        "est_profit_predicted": est_profit_predicted
    }


class OrderUpdateItem(BaseModel):
    id: Optional[int] = None
    product_id: Optional[int] = None
    purchase_price: Optional[float] = None
    quantity: int

class OrderUpdate(BaseModel):
    items: List[OrderUpdateItem]
    note: Optional[str] = None

@router.patch("/orders/{order_id}", summary="修改进货订单")
def update_purchase_order(
    order_id: str,
    update_data: OrderUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """修改待进货订单，支持更新现有项和添加新项"""
    from schemas.inventory import PurchaseCreate
    
    # 获取原有订单的第一条记录，用于同步订单日期和基本信息
    base_purchase = db.query(Purchase).filter(Purchase.order_id == order_id).first()
    if not base_purchase:
        raise HTTPException(status_code=404, detail="订单不存在")
    
    # 权限检查
    if not StoreService.check_store_access(db, current_user, base_purchase.store_id):
        raise HTTPException(status_code=403, detail="您无权修改此门店的订单")

    for item in update_data.items:
        if item.id:
            # 更新现有项
            p = db.query(Purchase).filter(
                Purchase.id == item.id,
                Purchase.order_id == order_id,
                Purchase.status == "pending"
            ).first()
            if p:
                if item.purchase_price is not None:
                    p.purchase_price = item.purchase_price
                p.quantity = item.quantity
                # 更新预计收益
                if p.predicted_price:
                    unit_profit = float(p.predicted_price) - float(p.purchase_price)
                    p.predicted_profit = unit_profit * item.quantity
        else:
            # 添加新项
            if item.product_id is None or item.purchase_price is None:
                continue
            
            # 使用 InventoryService 创建，会自动处理预测价
            new_purchase_data = PurchaseCreate(
                product_id=item.product_id,
                purchase_price=item.purchase_price,
                quantity=item.quantity,
                status="pending",
                store_id=base_purchase.store_id, # New items inherit store_id from existing order
                note=update_data.note or base_purchase.note
            )
            new_p = InventoryService.create_purchase(db, new_purchase_data)
            # 强行同步 order_id 和日期
            new_p.order_id = order_id
            new_p.purchase_date = base_purchase.purchase_date
            
    if update_data.note is not None:
        db.query(Purchase).filter(Purchase.order_id == order_id).update({"note": update_data.note})
        
    db.commit()
    return {"message": "订单更新成功"}


@router.get("/last-price/{product_id}", summary="获取商品最后一次进货单价")
def get_last_purchase_price(
    product_id: int,
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取指定商品最近一次的进货单价，用于前端自动填充"""
    # 权限检查
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            store_id = managed_ids[0] if managed_ids else None

    price = InventoryService.get_last_purchase_price(db, product_id, store_id=store_id)
    return {"price": price}


@router.get("", response_model=PurchaseListResponse, summary="获取进货记录列表")
def get_purchases(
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
    """获取进货记录列表（原始记录级别）"""
    if days and not start_date:
        from datetime import timedelta
        start_date = datetime.now() - timedelta(days=days)

    # Apply store access check before calling service
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="您无权访问该门店数据")
        else:
            # If no store_id is specified, filter by all managed stores
            store_id = managed_ids # Pass list of allowed store_ids to service
            if not managed_ids: # If user manages no stores, return empty list
                return PurchaseListResponse(items=[], total=0, page=page, page_size=page_size, total_amount=0)
    
    purchases, total, total_amount = InventoryService.get_purchases(
        db, page, page_size, product_id, store_id, start_date, end_date
    )
    
    items = []
    for p in purchases:
        product = ProductService.get_product_by_id(db, p.product_id)
        items.append(PurchaseResponse(
            id=p.id,
            product_id=p.product_id,
            product_name=product.name if product else "",
            product_code=product.code if product else "",
            purchase_price=float(p.purchase_price),
            quantity=p.quantity,
            predicted_price=float(p.predicted_price) if p.predicted_price else None,
            predicted_profit=float(p.predicted_profit) if p.predicted_profit else None,
            remaining_quantity=p.remaining_quantity,
            status=p.status,
            purchase_date=p.purchase_date,
            store_id=p.store_id,
            note=p.note
        ))
    
    return PurchaseListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_amount=total_amount
    )


@router.post("", response_model=PurchaseResponse, summary="创建进货记录")
def create_purchase(
    purchase_data: PurchaseCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """创建单条进货记录"""
    # 权限与门店 ID 修正
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if not purchase_data.store_id:
            if managed_ids:
                purchase_data.store_id = managed_ids[0]
            else:
                raise HTTPException(status_code=403, detail="您没有分配任何门店，无法创建进货记录")
        elif purchase_data.store_id not in managed_ids:
            raise HTTPException(status_code=403, detail="您无权在此门店创建进货记录")
    elif not purchase_data.store_id:
        # 超级管理员若未指定门店，尝试寻找默认门店
        from models.store import Store
        default_store = db.query(Store).filter(Store.is_default == True).first()
        if default_store:
            purchase_data.store_id = default_store.id
        
    product = ProductService.get_product_by_id(db, purchase_data.product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="商品不存在"
        )
    
    purchase = InventoryService.create_purchase(db, purchase_data)
    
    return PurchaseResponse(
        id=purchase.id,
        product_id=purchase.product_id,
        product_name=product.name,
        product_code=product.code,
        purchase_price=float(purchase.purchase_price),
        quantity=purchase.quantity,
        predicted_price=float(purchase.predicted_price) if purchase.predicted_price else None,
        predicted_profit=float(purchase.predicted_profit) if purchase.predicted_profit else None,
        remaining_quantity=purchase.remaining_quantity,
        purchase_date=purchase.purchase_date,
        store_id=purchase.store_id,
        note=purchase.note
    )


@router.post("/batch", summary="批量创建进货记录（订单）")
def create_purchase_batch(
    order_data: PurchaseOrderCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    创建进货订单（批量添加多个商品）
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
                raise HTTPException(status_code=403, detail="您没有分配任何门店，无法创建进货订单")
        elif order_data.store_id not in managed_ids:
            raise HTTPException(status_code=403, detail="您无权在此门店创建进货订单")
    elif not order_data.store_id:
        # 超级管理员若未指定门店，尝试寻找默认门店
        from models.store import Store
        default_store = db.query(Store).filter(Store.is_default == True).first()
        if default_store:
            order_data.store_id = default_store.id
    
    # 生成唯一订单号
    order_id = f"PO-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    
    results = []
    errors = []
    
    for idx, item in enumerate(order_data.items):
        product = ProductService.get_product_by_id(db, item.product_id)
        if not product:
            errors.append(f"第{idx + 1}项: 商品ID {item.product_id} 不存在")
            continue
        
        try:
            purchase_data = PurchaseCreate(
                product_id=item.product_id,
                purchase_price=item.purchase_price,
                quantity=item.quantity,
                status=order_data.status,
                store_id=order_data.store_id,
                note=order_data.note
            )
            purchase = InventoryService.create_purchase(db, purchase_data)
            
            # 更新 order_id
            purchase.order_id = order_id
            db.commit()
            
            results.append({
                "id": purchase.id,
                "product_id": purchase.product_id,
                "product_name": product.name,
                "quantity": purchase.quantity,
                "purchase_price": float(purchase.purchase_price)
            })
        except Exception as e:
            errors.append(f"第{idx + 1}项: {str(e)}")
    
    return {
        "order_id": order_id,
        "success_count": len(results),
        "items": results,
        "errors": errors,
        "status": order_data.status,
        "message": f"成功创建【{order_data.status}】状态订单 {order_id}，包含 {len(results)} 件商品" + (f"，{len(errors)} 条失败" if errors else "")
    }


@router.post("/orders/{order_id}/confirm", summary="确认进货订单入库")
def confirm_purchase_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    将待进货(pending)订单确认为已进货(completed)
    并正式记入库存（更新 remaining_quantity）
    """
    purchases = db.query(Purchase).filter(
        Purchase.order_id == order_id,
        Purchase.status == "pending"
    ).all()
    
    if not purchases:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到该订单或订单状态非待进货"
        )
    
    for p in purchases:
        p.status = "completed"
        p.remaining_quantity = p.quantity # 正式转入可用库存
    
    db.commit()
    return {"message": f"订单 {order_id} 已成功入库，库存已更新"}


@router.post("/orders/{order_id}/cancel", summary="取消进货订单")
def cancel_purchase_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """取消待进货订单"""
    purchases = db.query(Purchase).filter(
        Purchase.order_id == order_id,
        Purchase.status == "pending"
    ).all()
    
    if not purchases:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该订单无法取消（可能已完成或不存在）"
        )
    
    for p in purchases:
        p.status = "cancelled"
    
    db.commit()
    return {"message": f"订单 {order_id} 已取消"}


@router.post("/parse-file", summary="解析进货文件内容（仅预览）")
async def parse_purchase_file(
    file: UploadFile = File(..., description="Excel 或 CSV 文件"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    解析 Excel 或 CSV 文件并提取进货记录，仅用于预览。
    """
    filename = file.filename.lower()
    content = await file.read()
    
    try:
        if filename.endswith('.csv'):
            encodings = ['utf-8-sig', 'utf-8', 'gbk', 'gb2312']
            df = None
            for enc in encodings:
                try:
                    df = pd.read_csv(BytesIO(content), encoding=enc)
                    break
                except Exception:
                    continue
            if df is None:
                return {"existing": [], "missing": [], "errors": ["无法解析 CSV 编码"], "message": "解析失败"}
        else:
            try:
                # 尝试标准读取
                df = pd.read_excel(BytesIO(content))
            except Exception:
                try:
                    # 尝试强制 openpyxl
                    df = pd.read_excel(BytesIO(content), engine='openpyxl')
                except Exception as e:
                    return {"existing": [], "missing": [], "errors": [f"Excel 解析失败: {str(e)}"], "message": "解析失败"}

        # 列名映射 (增加更多变体)
        column_map = {
            "商品": ["商品名称", "商品名", "商品", "name", "product", "item", "货品"],
            "编号": ["商品编号", "编号", "code", "sku", "条码", "货号"],
            "价格": ["进货价", "单价", "价格", "purchase_price", "price", "unit_price", "成本"],
            "数量": ["数量", "数", "quantity", "qty", "amount"],
            "备注": ["备注", "说明", "note", "remark"]
        }
        
        def find_column(targets):
            targets_lower = [t.lower() for t in targets]
            for col in df.columns:
                col_str = str(col).strip().lower()
                if col_str in targets_lower:
                    return col
            return None

        col_name = find_column(column_map["商品"])
        col_code = find_column(column_map["编号"])
        col_price = find_column(column_map["价格"])
        col_qty = find_column(column_map["数量"])
        col_note = find_column(column_map["备注"])

        if not (col_name or col_code) or not col_price or not col_qty:
            return {
                "existing": [], "missing": [], "errors": ["未找到必需列：(商品名称 或 商品编号), 进货价, 数量"],
                "message": "解析文件失败，请检查表头"
            }

        existing_items = []
        missing_items = []
        errors = []
        
        for idx, row in df.iterrows():
            line_num = idx + 2
            
            # 获取商品名和编码，注意处理 nan 情况
            product_name = str(row.get(col_name, "")).strip() if col_name and pd.notna(row.get(col_name)) else ""
            product_code = str(row.get(col_code, "")).strip() if col_code and pd.notna(row.get(col_code)) else ""
            
            if not product_name and not product_code:
                continue
                
            try:
                raw_price = str(row.get(col_price, 0))
                p_val = raw_price.replace(',', '').replace('¥', '').replace('￥', '').strip()
                purchase_price = float(p_val)
                
                raw_qty = row.get(col_qty, 0)
                quantity = int(float(str(raw_qty)))  # 先转float再转int，处理 "10.0" 这种情况
            except (ValueError, TypeError):
                errors.append(f"第{line_num}行: 价格({row.get(col_price)})或数量({row.get(col_qty)})格式无效")
                continue
            
            note = str(row.get(col_note, "")) if col_note and pd.notna(row.get(col_note)) else ""
            if note in ["nan", "None"]: note = ""

            item_data = {
                "row": line_num,
                "raw_name": product_name,
                "raw_code": product_code,
                "purchase_price": purchase_price,
                "quantity": quantity,
                "note": note
            }

            # 匹配商品
            product = None
            if product_code and product_code != "nan":
                product = db.query(Product).filter(Product.code == product_code).first()
            if not product and product_name and product_name != "nan":
                product = db.query(Product).filter(Product.name == product_name).first()
            
            if product:
                item_data.update({
                    "product_id": product.id,
                    "product_name": product.name,
                    "product_code": product.code
                })
                existing_items.append(item_data)
            else:
                missing_items.append(item_data)
                
        return {
            "existing": existing_items,
            "missing": missing_items,
            "errors": errors,
            "message": f"解析完成：系统中存在 {len(existing_items)} 个商品，未找到 {len(missing_items)} 个商品",
            "total_parsed": len(existing_items) + len(missing_items) + len(errors)
        }
    except Exception as e:
        import traceback
        error_msg = f"服务器内部错误: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        return {"existing": [], "missing": [], "errors": [str(e)], "message": "解析过程发生崩溃"}


def _process_html_parsed_items(db: Session, parsed_items: list, store_id: Optional[int] = None):
    """
    通用处理解析后的商品项逻辑。
    性能优化：预加载门店所有商品至内存，避免逐条 DB 查询。
    """
    from services.prediction import PredictionService
    from models.product import Product
    import re
    
    # NOTE: 一次性加载门店下所有商品到内存，构建多维度查找表
    product_query = db.query(Product)
    if store_id:
        product_query = product_query.filter(Product.store_id == store_id)
    all_products = product_query.all()
    
    # 构建查找字典：名称 → 商品、编码 → 商品、别名 → 商品
    name_map = {}
    code_map = {}
    alias_map = {}
    for p in all_products:
        if p.name and p.name not in name_map:
            name_map[p.name] = p
        if p.code and p.code not in code_map:
            code_map[p.code] = p
        if p.alias:
            alias_map[p.alias] = p
    
    def _match_product(raw_name: str):
        """在内存中匹配商品，优先级：精确名称 > 编码 > 别名 > 模糊"""
        clean = raw_name.strip()
        # 精确匹配名称
        if clean in name_map:
            return name_map[clean]
        # 精确匹配编码
        if clean in code_map:
            return code_map[clean]
        # 别名匹配
        if clean in alias_map:
            return alias_map[clean]
        for alias_key, prod in alias_map.items():
            if clean in alias_key or alias_key in clean:
                return prod
        # 模糊匹配：去干扰字符后包含
        base = re.sub(r'[\s\(\)\uff08\uff09\-\_\.]', '', clean)
        if base and len(base) >= 4:
            for pname, prod in name_map.items():
                if base in pname or pname in base:
                    return prod
        return None
    
    existing_items = []
    missing_items = []
    errors = []
    seen_product_ids = set()
    seen_missing_names = set()
    
    # 抽取第一波匹配
    matched_products = [] # List of (item_data, product_obj)
    
    for idx, item in enumerate(parsed_items):
        try:
            product_name = item["raw_name"]
            product = _match_product(product_name)
            
            item_data = {
                "row": idx + 1,
                "raw_name": product_name,
                "raw_code": "",
                "purchase_price": item["purchase_price"],
                "quantity": item["quantity"],              # 可用量（配额限量）
                "orderable_qty": item.get("orderable_qty", item["quantity"]),  # 可订量
                "note": "平台采集导入"
            }
            
            if product:
                if product.id in seen_product_ids:
                    continue
                seen_product_ids.add(product.id)
                matched_products.append((item_data, product))
            else:
                if product_name in seen_missing_names:
                    continue
                seen_missing_names.add(product_name)
                missing_items.append(item_data)
        except Exception as e:
            errors.append(f"解析第 {idx+1} 条数据时出错: {str(e)}")
            continue
    
    # NOTE: 批量获取预测数据（减少 DB 往返次数）
    # 智能回退：先按门店查，如果数据量不足则回退全局查询
    if matched_products:
        p_ids = [p[1].id for p in matched_products]
        batch_predictions = {}
        
        try:
            batch_predictions = PredictionService.get_predictions_batch(db, p_ids, store_id=store_id)
            # 检查有多少商品有价格数据
            with_price = sum(1 for pid in p_ids if batch_predictions.get(pid, {}).get("current_price") is not None)
            print(f"[_process_html_parsed_items] batch(store_id={store_id}): {len(batch_predictions)} items, with_price={with_price}/{len(p_ids)}")
            
            # 如果门店查询结果不足 30%，回退到全局查询
            if store_id and with_price < len(p_ids) * 0.3:
                print(f"[_process_html_parsed_items] 门店数据不足，回退全局查询...")
                global_predictions = PredictionService.get_predictions_batch(db, p_ids, store_id=None)
                global_with_price = sum(1 for pid in p_ids if global_predictions.get(pid, {}).get("current_price") is not None)
                print(f"[_process_html_parsed_items] 全局查询: with_price={global_with_price}/{len(p_ids)}")
                
                # 合并：优先使用门店数据，没有则用全局数据
                for pid in p_ids:
                    store_pred = batch_predictions.get(pid, {})
                    if store_pred.get("current_price") is None:
                        global_pred = global_predictions.get(pid, {})
                        if global_pred.get("current_price") is not None:
                            batch_predictions[pid] = global_pred
                            
        except Exception as e:
            import traceback
            print(f"[_process_html_parsed_items] batch_predictions FAILED: {e}")
            print(traceback.format_exc())
            # 回退：不限门店逐个获取
            for pid in p_ids:
                try:
                    batch_predictions[pid] = PredictionService.get_prediction(db, pid)
                except Exception:
                    batch_predictions[pid] = {}
            print(f"[_process_html_parsed_items] fallback: {len(batch_predictions)} items")
            
        for item_data, product in matched_products:
            prediction = batch_predictions.get(product.id, {})
            item_data.update({
                "product_id": product.id,
                "product_name": product.name,
                "product_code": product.code,
                "current_price": prediction.get("current_price"),
                "predicted_price": prediction.get("predicted_price")
            })
            existing_items.append(item_data)
    
    # 统计有价格数据的商品数
    with_price = sum(1 for it in existing_items if it.get("current_price") is not None)
    print(f"[_process_html_parsed_items] parsed={len(parsed_items)}, matched={len(existing_items)}, with_price={with_price}, missing={len(missing_items)}, errors={len(errors)}")
    return {
        "existing": existing_items,
        "missing": missing_items,
        "errors": errors,
        "message": f"网页解析完成：匹配 {len(existing_items)} 个商品，未匹配 {len(missing_items)} 个商品",
        "total_parsed": len(parsed_items)
    }




@router.post("/parse-order-text", summary="直接解析 HTML 文本内容")
async def parse_order_html_text(
    payload: dict,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    通过前端传来的 HTML 文本进行解析。
    """
    html_str = payload.get("html", "")
    if not html_str:
        return {"existing": [], "missing": [], "errors": ["HTML 内容为空"], "message": "解析失败"}
        
    try:
        # 确定门店 ID
        effective_store_id = None
        if current_user.role != "super_admin":
            from services.store import StoreService
            managed_stores = StoreService.get_stores(db, current_user)
            effective_store_id = managed_stores[0].id if managed_stores else None
        else:
            from models.store import Store
            default_store = db.query(Store).filter(Store.is_default == True).first()
            effective_store_id = default_store.id if default_store else None

        parsed_items = InventoryService.parse_order_html(html_str)
        return _process_html_parsed_items(db, parsed_items, store_id=effective_store_id)
    except Exception as e:
        return {"existing": [], "missing": [], "errors": [str(e)], "message": "解析过程发生崩溃"}

@router.post("/parse-order-html", summary="解析辅助订货 HTML 内容")
async def parse_order_html_file(
    file: UploadFile = File(..., description="HTML 文件"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    解析卷烟订货平台 HTML 并提取进货记录，仅用于预览。
    """
    content = await file.read()
    try:
        try:
            html_str = content.decode('utf-8')
        except UnicodeDecodeError:
            try:
                html_str = content.decode('gbk')
            except UnicodeDecodeError:
                return {"existing": [], "missing": [], "errors": ["文件编码不合法，请使用 UTF-8 或 GBK"], "message": "解析失败"}
        
        # 确定门店 ID
        effective_store_id = None
        if current_user.role != "super_admin":
            from services.store import StoreService
            managed_stores = StoreService.get_stores(db, current_user)
            effective_store_id = managed_stores[0].id if managed_stores else None
        else:
            from models.store import Store
            default_store = db.query(Store).filter(Store.is_default == True).first()
            effective_store_id = default_store.id if default_store else None
        
        parsed_items = InventoryService.parse_order_html(html_str)
        print(f"[parse-order-html] HTML len={len(html_str)}, parsed_items={len(parsed_items)}, store_id={effective_store_id}")
        
        result = _process_html_parsed_items(db, parsed_items, store_id=effective_store_id)
        # 附加调试信息
        result["debug_info"] = {
            "html_length": len(html_str),
            "parsed_from_html": len(parsed_items),
            "store_id": effective_store_id,
            "first_5_parsed": [p["raw_name"] for p in parsed_items[:5]]
        }
        return result
        
    except Exception as e:
        import traceback
        print(f"辅助订货解析崩溃: {str(e)}")
        print(traceback.format_exc())
        return {"existing": [], "missing": [], "errors": [str(e)], "message": "服务器解析崩溃，请检查文件格式"}


@router.post("/parse-swap-html", summary="解析互换辅助 HTML 内容")
async def parse_swap_html_file(
    file: UploadFile = File(..., description="HTML 文件"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    解析卷烟订货平台 互换申请 HTML 并提取商品。
    """
    content = await file.read()
    try:
        try:
            html_str = content.decode('utf-8')
        except UnicodeDecodeError:
            try:
                html_str = content.decode('gbk')
            except UnicodeDecodeError:
                return {"existing": [], "missing": [], "errors": ["文件编码不合法，请使用 UTF-8 或 GBK"], "message": "解析失败"}
                
        parsed_items = InventoryService.parse_swap_html(html_str)
        
        existing_items = []
        missing_items = []
        errors = []
        
        # 确定门店 ID
        effective_store_id = None
        if current_user.role != "super_admin":
            from services.store import StoreService
            managed_stores = StoreService.get_stores(db, current_user)
            effective_store_id = managed_stores[0].id if managed_stores else None
        else:
            from models.store import Store
            default_store = db.query(Store).filter(Store.is_default == True).first()
            effective_store_id = default_store.id if default_store else None
            
        from services.product import ProductService
        from services.prediction import PredictionService
        
        for idx, item in enumerate(parsed_items):
            try:
                line_num = idx + 1
                product_name = item["raw_name"]
                
                # 匹配商品 - 使用统一的高级匹配逻辑
                product = ProductService.get_product_by_name_or_code(db, product_name, store_id=effective_store_id)
                    
                item_data = {
                    "row": line_num,
                    "raw_name": product_name,
                    "raw_code": "",
                    "purchase_price": item["purchase_price"],
                    "quantity": item["quantity"],  # 可用量
                    "order_quantity": item.get("orderable_qty", item["quantity"]), # 订购量（优先取可订量）
                    "note": "互换申请导入"
                }
                
                if product:
                    prediction = PredictionService.get_prediction(db, product.id, store_id=effective_store_id)
                    item_data.update({
                        "product_id": product.id,
                        "product_name": product.name,
                        "product_code": product.code,
                        "current_price": prediction.get("current_price"),
                        "predicted_price": prediction.get("predicted_price")
                    })
                    existing_items.append(item_data)
                else:
                    missing_items.append(item_data)
            except Exception as e:
                errors.append(f"解析第 {idx+1} 条数据时出错: {str(e)}")
                continue
                
        return {
            "existing": existing_items,
            "missing": missing_items,
            "errors": errors,
            "message": f"互换解析完成：匹配 {len(existing_items)} 个商品，未匹配 {len(missing_items)} 个商品",
            "total_parsed": len(parsed_items)
        }
    except Exception as e:
        import traceback
        print(f"互换辅助解析崩溃: {str(e)}")
        print(traceback.format_exc())
        return {"existing": [], "missing": [], "errors": [str(e)], "message": "服务器解析崩溃，请检查文件格式"}


@router.post("/import", summary="Excel批量导入进货记录")
async def import_purchases(
    file: UploadFile = File(..., description="Excel文件"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """从 Excel 批量导入进货记录"""
    content = await file.read()
    success_count, errors = InventoryService.import_purchases_from_excel(db, content)
    
    return {
        "success_count": success_count,
        "errors": errors,
        "message": f"成功导入 {success_count} 条记录" + (f"，{len(errors)} 条失败" if errors else "")
    }


@router.get("/template/download", summary="下载进货导入模板")
def download_template():
    """下载进货记录导入 Excel 模板"""
    df = pd.DataFrame({
        "商品名称": ["示例商品1", "示例商品2"],
        "商品编号": ["P001", "P002"],
        "进货价": [100.00, 200.00],
        "数量": [10, 20],
        "备注": ["", ""]
    })
    
    output = BytesIO()
    df.to_excel(output, index=False)
    output.seek(0)
    
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=purchase_template.xlsx"}
    )

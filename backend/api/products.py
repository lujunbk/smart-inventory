"""
商品管理 API 路由
"""

from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import pandas as pd
from io import BytesIO

from database import get_db
from schemas.product import (
    ProductCreate, ProductUpdate, ProductResponse, ProductListResponse
)
from services.product import ProductService
from services.prediction import PredictionService
from services.inventory import InventoryService
from services.store import StoreService
from api.auth import get_current_user

router = APIRouter(prefix="/api/products", tags=["商品管理"])


@router.get("/{product_id}/stats", summary="获取商品数据报表统计")
def get_product_stats(
    product_id: int,
    days: int = Query(30, description="统计天数"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
    store_id: Optional[int] = Query(None, description="门店ID筛选")
):
    """
    获取商品的数据报表统计信息
    包括最近 30 天的进货、回收统计和每日趋势
    """
    # 权限检查
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            # 如果没传，默认取第一个
            store_id = managed_ids[0] if managed_ids else -1
    
    return InventoryService.get_product_stats(db, product_id, days, store_id=store_id, start_date=start_date, end_date=end_date)


@router.get("", response_model=ProductListResponse, summary="获取商品列表")
def get_products(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=1000, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词"),
    category_id: Optional[int] = Query(None, description="分类ID"),
    status: Optional[int] = Query(None, description="状态"),
    store_id: Optional[int] = Query(None, description="门店ID"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    获取商品列表
    
    支持分页、搜索（按名称/编号/别名）、分类筛选
    """
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id:
            if store_id not in managed_ids:
                 raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            # 默认取第一个管理的门店以获取该店售价，如果没有门店则设为 -1 确保查不出数据
            store_id = managed_ids[0] if managed_ids else -1

    products, total = ProductService.get_products(
        db, page, page_size, search, category_id, status, store_id
    )
    
    # 获取所有商品 ID 用于批量查询
    product_ids = [p.id for p in products]
    
    # 批量获取库存和预测信息，避免 N+1
    stocks = ProductService.get_products_stock_batch(db, product_ids, store_id=store_id)
    predictions = PredictionService.get_predictions_batch(db, product_ids, store_id=store_id)
    
    # 批量获取门店售价
    store_prices = {}
    if store_id:
        store_prices = StoreService.get_store_product_prices_map(db, store_id, product_ids)
    
    items = []
    for product in products:
        stock_quantity, stock_value = stocks.get(product.id, (0, 0.0))
        prediction = predictions.get(product.id, {})
        
        curr_p = prediction.get("current_price") or 0.0
        pred_p = prediction.get("predicted_price") or 0.0
        
        item = ProductResponse(
            id=product.id,
            code=product.code,
            name=product.name,
            alias=product.alias,
            category_id=product.category_id,
            category_name=product.category.name if product.category else None,
            status=product.status,
            selling_price=product.selling_price,
            store_selling_price=store_prices.get(product.id),
            description=product.description,
            create_time=product.create_time,
            update_time=product.update_time,
            stock_quantity=stock_quantity,
            stock_value=stock_value,
            current_price=prediction.get("current_price"),
            predicted_price=prediction.get("predicted_price"),
            stock_value_current=curr_p * stock_quantity,
            stock_value_predicted=pred_p * stock_quantity,
            trend=prediction.get("trend"),
            confidence_score=prediction.get("confidence_score"),
            daily_change_pct=prediction.get("daily_change_pct"),
            pack_code=product.pack_code,
            pack_price=float(product.pack_price) if product.pack_price else None
        )
        items.append(item)
    
    return ProductListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size
    )


@router.post("", response_model=ProductResponse, summary="创建商品")
def create_product(
    product_data: ProductCreate,
    store_id: Optional[int] = Query(None, description="门店ID"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """创建新商品"""
    # 权限检查与门店确定
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权操作该门店商品")
        else:
            store_id = managed_ids[0] if managed_ids else None
    
    product = ProductService.create_product(db, product_data, store_id=store_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该门店下已存在相同编号的商品"
        )
    return ProductResponse(
        id=product.id,
        code=product.code,
        name=product.name,
        alias=product.alias,
        category_id=product.category_id,
        status=product.status,
        selling_price=product.selling_price,
        pack_code=product.pack_code,
        pack_price=float(product.pack_price) if product.pack_price else None,
        description=product.description,
        create_time=product.create_time,
        update_time=product.update_time,
        stock_quantity=0,
        stock_value=0.0
    )


@router.get("/{product_id}", response_model=ProductResponse, summary="获取商品详情")
def get_product(
    product_id: int,
    store_id: Optional[int] = Query(None, description="门店ID"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """根据 ID 获取商品详情"""
    product = ProductService.get_product_by_id(db, product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="商品不存在"
        )
    
    # 权限检查
    if not StoreService.check_store_access(db, current_user, product.store_id):
         raise HTTPException(status_code=403, detail="无权访问该商品数据")
    
    stock_quantity, stock_value = ProductService.get_product_stock(db, product.id, store_id=store_id)
    prediction = PredictionService.get_prediction(db, product.id, store_id=store_id)
    
    store_selling_price = None
    if store_id:
        store_selling_price = StoreService.get_product_price(db, store_id, product.id)
    
    curr_p = prediction.get("current_price") or 0.0
    pred_p = prediction.get("predicted_price") or 0.0
    
    return ProductResponse(
        id=product.id,
        code=product.code,
        name=product.name,
        alias=product.alias,
        category_id=product.category_id,
        category_name=product.category.name if product.category else None,
        status=product.status,
        selling_price=product.selling_price,
        store_selling_price=store_selling_price,
        description=product.description,
        create_time=product.create_time,
        update_time=product.update_time,
        stock_quantity=stock_quantity,
        stock_value=stock_value,
        current_price=prediction.get("current_price"),
        predicted_price=prediction.get("predicted_price"),
        stock_value_current=curr_p * stock_quantity,
        stock_value_predicted=pred_p * stock_quantity,
        trend=prediction.get("trend"),
        confidence_score=prediction.get("confidence_score"),
        daily_change_pct=prediction.get("daily_change_pct"),
        pack_code=product.pack_code,
        pack_price=float(product.pack_price) if product.pack_price else None
    )


@router.put("/{product_id}", response_model=ProductResponse, summary="更新商品")
def update_product(
    product_id: int,
    product_data: ProductUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """更新商品信息"""
    product = ProductService.get_product_by_id(db, product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="商品不存在"
        )
        
    # 权限检查
    if not StoreService.check_store_access(db, current_user, product.store_id):
         raise HTTPException(status_code=403, detail="无权更新该商品")

    product = ProductService.update_product(db, product_id, product_data)
    
    stock_quantity, stock_value = ProductService.get_product_stock(db, product.id)
    
    return ProductResponse(
        id=product.id,
        code=product.code,
        name=product.name,
        alias=product.alias,
        category_id=product.category_id,
        category_name=product.category.name if product.category else None,
        status=product.status,
        selling_price=product.selling_price,
        description=product.description,
        create_time=product.create_time,
        update_time=product.update_time,
        stock_quantity=stock_quantity,
        stock_value=stock_value,
        pack_code=product.pack_code,
        pack_price=float(product.pack_price) if product.pack_price else None
    )


@router.delete("/{product_id}", summary="删除商品")
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    删除商品
    
    若有库存，仅停用不删除
    """
    # 获取商品信息进行权限检查
    product = ProductService.get_product_by_id(db, product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="商品不存在"
        )
        
    # 权限检查
    if not StoreService.check_store_access(db, current_user, product.store_id):
         raise HTTPException(status_code=403, detail="无权删除该商品")
         
    success, message = ProductService.delete_product(db, product_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    return {"message": message}


@router.post("/import", summary="Excel批量导入商品")
async def import_products(
    file: UploadFile = File(..., description="Excel文件"),
    store_id: Optional[int] = Query(None, description="门店ID"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    从 Excel 批量导入商品
    
    期望列：编号, 名称, 别名（可选）, 分类（可选）
    """
    # 权限检查与门店确定
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权操作该门店商品")
        else:
            store_id = managed_ids[0] if managed_ids else None

    content = await file.read()
    success_count, errors = ProductService.import_from_excel(db, content, store_id=store_id)
    
    return {
        "success_count": success_count,
        "errors": errors,
        "message": f"成功导入 {success_count} 条记录" + (f"，{len(errors)} 条失败" if errors else "")
    }


@router.get("/template/download", summary="下载导入模板")
def download_template():
    """下载商品导入 Excel 模板"""
    df = pd.DataFrame({
        "编号": ["P001", "P002"],
        "名称": ["示例商品1", "示例商品2"],
        "别名": ["别名1", ""],
        "分类": ["", ""]
    })
    
    output = BytesIO()
    df.to_excel(output, index=False)
    output.seek(0)
    
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=product_template.xlsx"}
    )

"""
分类管理 API 路由
"""

from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from database import get_db
from models.product import Category
from schemas.product import CategoryCreate, CategoryResponse
from services.product import ProductService
from api.auth import get_current_user

router = APIRouter(prefix="/api/categories", tags=["分类管理"])


@router.get("", response_model=List[CategoryResponse], summary="获取分类列表")
def get_categories(
    parent_id: Optional[int] = Query(None, description="父分类ID"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取分类列表，可按父分类筛选"""
    if current_user.role != "super_admin":
        from services.store import StoreService
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            # 默认取第一个
            store_id = managed_ids[0] if managed_ids else -1
            
    categories = ProductService.get_categories(db, parent_id, store_id=store_id)
    return categories


@router.post("", response_model=CategoryResponse, summary="创建分类")
def create_category(
    category_data: CategoryCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """创建新分类"""
    store_id = category_data.store_id
    
    # 权限检查与门店 ID 修正
    if current_user.role != "super_admin":
        from services.store import StoreService
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        
        if not store_id:
            if managed_ids:
                store_id = managed_ids[0]
            else:
                raise HTTPException(status_code=403, detail="您没有分配任何门店，无法创建分类")
        elif store_id not in managed_ids:
            raise HTTPException(status_code=403, detail="您无权在该门店创建分类")
    elif not store_id:
        # 尝试使用默认门店
        from models.store import Store
        default_store = db.query(Store).filter(Store.is_default == True).first()
        if default_store:
            store_id = default_store.id

    category = ProductService.create_category(
        db,
        name=category_data.name,
        parent_id=category_data.parent_id,
        description=category_data.description,
        store_id=store_id
    )
    if not category:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="同名分类在该门店已存在"
        )
    return category


@router.patch("/{category_id}", response_model=CategoryResponse, summary="更新分类")
def update_category(
    category_id: int,
    category_data: CategoryCreate,  # 可以复用，也可以定义专门的 Update
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """更新分类信息"""
    # 权限检查
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="分类不存在")
        
    from services.store import StoreService
    if not StoreService.check_store_access(db, current_user, category.store_id):
        raise HTTPException(status_code=403, detail="您无权修改该门店的分类")

    category = ProductService.update_category(
        db,
        category_id=category_id,
        name=category_data.name,
        parent_id=category_data.parent_id,
        description=category_data.description
    )
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="分类不存在"
        )
    return category


@router.delete("/{category_id}", summary="删除分类")
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """删除分类（需无子分类和关联商品）"""
    # 权限检查
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="分类不存在")
        
    from services.store import StoreService
    if not StoreService.check_store_access(db, current_user, category.store_id):
        raise HTTPException(status_code=403, detail="您无权删除该门店的分类")

    success, message = ProductService.delete_category(db, category_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    return {"message": message}

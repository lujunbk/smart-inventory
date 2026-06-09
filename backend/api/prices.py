"""
价格预测 API 路由
"""

from typing import Optional
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import pandas as pd
from io import BytesIO
from sqlalchemy import func
from database import get_db
from models.product import Product
from schemas.price import PriceRecordCreate, PriceRecordResponse, PredictionResponse, PriceRecordBatchCreate
from services.prediction import PredictionService
from services.product import ProductService
from services.store import StoreService
from api.auth import get_current_user

router = APIRouter(prefix="/api/prices", tags=["价格预测"])


@router.get("/records", summary="获取价格记录列表")
def get_price_records(
    product_id: int = Query(..., description="商品ID"),
    days: int = Query(30, ge=7, le=365, description="查询天数"),
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """获取商品的价格历史记录"""
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            store_id = managed_ids[0] if managed_ids else None
            
    records = PredictionService.get_price_records(db, product_id, days, store_id=store_id)
    
    items = []
    for r in records:
        product = ProductService.get_product_by_id(db, r.product_id)
        items.append(PriceRecordResponse(
            id=r.id,
            product_id=r.product_id,
            product_name=product.name if product else "",
            price=float(r.price),
            record_date=r.record_date,
            note=r.note
        ))
    
    return {"items": items, "total": len(items)}


@router.post("/records", response_model=PriceRecordResponse, summary="添加价格记录")
def create_price_record(
    record_data: PriceRecordCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """手动添加价格记录"""
    if record_data.store_id:
        if not StoreService.check_store_access(db, current_user, record_data.store_id):
             raise HTTPException(status_code=403, detail="您无权为此门店添加价格记录")
    
    product = ProductService.get_product_by_id(db, record_data.product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="商品不存在"
        )
    
    record = PredictionService.create_price_record(
        db,
        product_id=record_data.product_id,
        price=record_data.price,
        record_date=record_data.record_date,
        store_id=record_data.store_id,
        note=record_data.note
    )
    
    return PriceRecordResponse(
        id=record.id,
        product_id=record.product_id,
        product_name=product.name,
        price=float(record.price),
        record_date=record.record_date,
        note=record.note
    )


@router.post("/batch", summary="批量添加价格记录")
def create_price_record_batch(
    batch_data: PriceRecordBatchCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """批量添加价格记录（支持一次添加多个商品）"""
    if batch_data.store_id:
        if not StoreService.check_store_access(db, current_user, batch_data.store_id):
             raise HTTPException(status_code=403, detail="您无权为此门店批量添加价格记录")
    
    results = []
    errors = []
    
    for idx, item in enumerate(batch_data.items):
        product = ProductService.get_product_by_id(db, item.product_id)
        if not product:
            errors.append(f"第{idx + 1}项: 商品ID {item.product_id} 不存在")
            continue
            
        try:
            # 优先使用批量提交的 store_id，如果没有则尝试使用项中的 store_id
            target_store_id = batch_data.store_id or item.store_id
            
            record = PredictionService.create_price_record(
                db,
                product_id=item.product_id,
                price=item.price,
                record_date=item.record_date,
                store_id=target_store_id,
                note=item.note
            )
            results.append({
                "product_name": product.name,
                "price": float(record.price),
                "date": str(record.record_date)
            })
        except Exception as e:
            errors.append(f"第{idx + 1}项: {str(e)}")
    
    return {
        "success_count": len(results),
        "items": results,
        "errors": errors,
        "message": f"成功添加 {len(results)} 条记录" + (f"，{len(errors)} 条失败" if errors else "")
    }


@router.post("/parse-file", summary="解析价格文件内容（不存入数据库）")
async def parse_price_file(
    file: UploadFile = File(..., description="Excel 或 CSV 文件"),
    store_id: Optional[int] = Query(None, description="所属门店ID"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    解析 Excel 或 CSV 文件并提取商品价格记录，仅用于预览。
    """
    # 权限检查与门店确定
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权操作该门店数据")
        else:
            store_id = managed_ids[0] if managed_ids else None

    filename = file.filename.lower()
    content = await file.read()
    errors = []
    items = []
    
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
                throw_msg = "无法识别文件编码，请使用 UTF-8 或 GBK 编码的 CSV"
                return {"items": [], "errors": [throw_msg], "message": "解析失败"}
        else:
            try:
                df = pd.read_excel(BytesIO(content))
            except Exception:
                try:
                    df = pd.read_excel(BytesIO(content), engine='openpyxl')
                except Exception as e:
                    return {"items": [], "errors": [f"Excel 解析失败: {str(e)}"], "message": "解析失败"}
        
        column_map = {
            "商品名称": ["商品名称", "商品", "name", "product", "item"],
            "价格": ["价格", "回收价", "进价", "price", "amount", "value"],
            "日期": ["日期", "时间", "date", "time", "day"],
            "备注": ["备注", "说明", "note", "remark", "comment"]
        }
        
        def find_column(targets):
            targets_lower = [t.lower() for t in targets]
            for col in df.columns:
                col_str = str(col).strip().lower()
                if col_str in targets_lower:
                    return col
            return None

        name_col = find_column(column_map["商品名称"])
        price_col = find_column(column_map["价格"])
        date_col = find_column(column_map["日期"])
        note_col = find_column(column_map["备注"])

        if not name_col or not price_col:
            found_cols = ", ".join([str(c) for c in df.columns])
            return {
                "items": [],
                "errors": [f"未找到必需的列：'商品名称' 和 '价格'。检测到列名：[{found_cols}]"],
                "message": "解析文件失败，请检查表头"
            }

        existing_items = []
        missing_items = []
        errors = []
        
        for idx, row in df.iterrows():
            line_num = idx + 2
            product_val = str(row.get(name_col, "")).strip()
            
            if not product_val or product_val in ["nan", "None", ""]:
                continue
            
            price = 0.0
            try:
                raw_price = str(row.get(price_col, 0))
                p_val = raw_price.replace(',', '').replace('¥', '').replace('￥', '').strip()
                price = float(p_val)
            except (ValueError, TypeError):
                errors.append(f"第{line_num}行: 价格格式无效 '{row.get(price_col)}'")
                continue

            record_date = date.today()
            if date_col and pd.notna(row[date_col]):
                try:
                    record_date = pd.to_datetime(row[date_col]).date()
                except:
                    pass
            
            note = str(row.get(note_col, "")) if note_col and pd.notna(row.get(note_col)) else ""
            if note in ["nan", "None"]: note = ""

            item_data = {
                "row": line_num,
                "raw_name": product_val,
                "price": price,
                "record_date": record_date.isoformat(),
                "note": note
            }

            # 使用统一的高级属性匹配逻辑
            product = ProductService.get_product_by_name_or_code(db, product_val, store_id=store_id)
            
            if product:
                item_data.update({
                    "product_id": product.id,
                    "product_name": product.name,
                    "product_code": product.code
                })
                existing_items.append(item_data)
            else:
                missing_items.append(item_data)
            
        import math
        from decimal import Decimal
        def safe_convert(val):
            if isinstance(val, dict):
                return {k: safe_convert(v) for k, v in val.items()}
            elif isinstance(val, list):
                return [safe_convert(x) for x in val]
            elif isinstance(val, (float, Decimal)):
                f_val = float(val)
                if math.isnan(f_val) or math.isinf(f_val):
                    return 0.0
                return f_val
            return val

        resp_data = {
            "existing": existing_items,
            "missing": missing_items,
            "errors": errors,
            "message": f"解析完成：系统中存在 {len(existing_items)} 个商品，未找到 {len(missing_items)} 个商品",
            "total_parsed": len(existing_items) + len(missing_items) + len(errors)
        }
        return safe_convert(resp_data)
        
    except Exception as e:
        import traceback
        print(f"DEBUG: Parse-file Exception: {str(e)}")
        print(traceback.format_exc())
        return {
            "existing": [],
            "missing": [],
            "errors": [f"服务器处理失败: {str(e)}"],
            "message": "解析发生严重错误"
        }


@router.get("/predict/{product_id}", response_model=PredictionResponse, summary="获取价格预测")
def get_prediction(
    product_id: int,
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    获取商品的价格预测
    """
    if current_user.role != "super_admin":
        managed_stores = StoreService.get_stores(db, current_user)
        managed_ids = [s.id for s in managed_stores]
        if store_id:
            if store_id not in managed_ids:
                raise HTTPException(status_code=403, detail="无权访问该门店数据")
        else:
            store_id = managed_ids[0] if managed_ids else None

    try:
        prediction = PredictionService.get_prediction(db, product_id, store_id=store_id)
        
        if "error" in prediction:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=prediction["error"]
            )
        
        import math
        from decimal import Decimal
        def safe_convert(val):
            if isinstance(val, dict):
                return {k: safe_convert(v) for k, v in val.items()}
            elif isinstance(val, list):
                return [safe_convert(x) for x in val]
            elif isinstance(val, (float, Decimal)):
                f_val = float(val)
                if math.isnan(f_val) or math.isinf(f_val):
                    return 0.0
                return f_val
            return val
            
        return safe_convert(PredictionResponse(**prediction).dict())
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        err_msg = f"Prediction failed for product {product_id}: {str(e)}\n{traceback.format_exc()}"
        print(err_msg)
        raise HTTPException(
            status_code=500,
            detail=err_msg
        )


@router.get("/predict-all", summary="获取所有商品的价格预测")
def get_all_predictions(
    store_id: Optional[int] = Query(None, description="门店ID筛选"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    批量获取所有商品的价格预测概要
    一次性返回，避免前端逐个请求
    """
    try:
        if current_user.role != "super_admin":
            managed_stores = StoreService.get_stores(db, current_user)
            managed_ids = [s.id for s in managed_stores]
            if store_id is not None:
                if store_id not in managed_ids:
                    raise HTTPException(status_code=403, detail="无权访问该门店数据")
            else:
                store_id = managed_ids[0] if managed_ids else None
                if store_id is None:
                    return {"items": [], "total": 0}

        query = db.query(Product).filter(Product.status == 1)
        if store_id:
            query = query.filter(Product.store_id == store_id)
        products = query.all()
        results = []
        
        # 批量获取预测
        product_ids = [p.id for p in products]
        predictions_map = PredictionService.get_predictions_batch(db, product_ids, store_id=store_id)
        
        for product in products:
            prediction = predictions_map.get(product.id)
            if not prediction or "error" in prediction:
                continue
            
            # 注意：不再在 GET 请求中批量刷新数据库缓存（save_prediction），
            # 以免在产品数量较多时因频繁 commit 导致 SQLite 锁定或超时。
                
            results.append({
                "product_id": product.id,
                "product_name": product.name,
                "product_code": product.code,
                "current_price": prediction.get("current_price"),
                "predicted_price": prediction.get("predicted_price"),
                "confidence_score": prediction.get("confidence_score"),
                "trend": prediction.get("trend"),
                "price_diff_percent": prediction.get("price_diff_percent"),
                "data_points": prediction.get("data_points", 0),
                "buy_score": prediction.get("buy_score"),
                "message": prediction.get("message")
            })
        
        import math
        from decimal import Decimal
        def safe_convert(val):
            if isinstance(val, dict):
                return {k: safe_convert(v) for k, v in val.items()}
            elif isinstance(val, list):
                return [safe_convert(x) for x in val]
            elif isinstance(val, (float, Decimal)):
                f_val = float(val)
                if math.isnan(f_val) or math.isinf(f_val):
                    return 0.0
                return f_val
            return val

        return safe_convert({"items": results, "total": len(results)})
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        err_detail = f"Batch prediction failed: {str(e)}\n{traceback.format_exc()}"
        print(err_detail)
        raise HTTPException(status_code=500, detail="获取批量预测失败，请检查数据状态或联系管理员")


@router.get("/template/download", summary="下载价格导入模板")
def download_template():
    """下载价格记录导入 Excel 模板"""
    df = pd.DataFrame({
        "商品名称": ["示例商品1", "示例商品2"],
        "价格": [120.00, 230.00],
        "日期": ["2026-02-01", "2026-02-02"],
        "备注": ["", ""]
    })
    
    output = BytesIO()
    df.to_excel(output, index=False)
    output.seek(0)
    
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=price_template.xlsx"}
    )

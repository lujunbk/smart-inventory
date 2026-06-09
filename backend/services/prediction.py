"""
价格预测服务模块
实现简单的价格预测算法（MVP 版本）
"""

from typing import List, Optional, Dict, Any
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
import numpy as np
from decimal import Decimal

from models.product import Product
from models.price import PriceRecord, PricePrediction, TrendType, VolatilityLevel
from models.inventory import Purchase


class PredictionService:
    """价格预测服务类"""
    
    # 预测所需的最少数据点 (降至 1 条，满足用户快速看到预测的需求)
    MIN_DATA_POINTS = 1
    
    @staticmethod
    def get_price_records(
        db: Session,
        product_id: int,
        days: int = 30,
        store_id: Optional[int] = None
    ) -> List[PriceRecord]:
        """获取商品最近 N 天的价格记录"""
        start_date = date.today() - timedelta(days=days)
        
        query = db.query(PriceRecord).filter(
            PriceRecord.product_id == product_id,
            PriceRecord.record_date >= start_date
        )
        if store_id:
            query = query.filter(PriceRecord.store_id == store_id)
        return query.order_by(PriceRecord.record_date.asc()).all()
    
    @staticmethod
    def create_price_record(
        db: Session,
        product_id: int,
        price: float,
        record_date: date,
        store_id: Optional[int] = None,
        note: Optional[str] = None
    ) -> PriceRecord:
        """创建价格记录"""
        record = PriceRecord(
            product_id=product_id,
            price=price,
            record_date=record_date,
            store_id=store_id,
            note=note
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        
        # 实时触发一次预测更新并保存到缓存表，确保库存查询等汇总地方数据准确
        try:
            # 获取该门店在该商品上的特定预测
            prediction = PredictionService.get_prediction(db, product_id, store_id=store_id)
            PredictionService.save_prediction(db, product_id, prediction, store_id=store_id)
        except Exception as e:
            import logging
            logging.error(f"Auto prediction update failed for product {product_id}: {str(e)}")
            
        return record
    
    @classmethod
    def calculate_prediction(
        cls, 
        prices: List[float], 
        days_x: Optional[List[int]] = None,
        last_purchase_price: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        计算预测结果
        深度智能算法 5.0：全感知集成引擎 (REC + Weekly Cycle + Frequency Bias)
        """
        n_orig = len(prices)
        if n_orig < cls.MIN_DATA_POINTS:
            return {
                "error": f"需要至少 {cls.MIN_DATA_POINTS} 个数据点",
                "data_points": n_orig
            }
        
        prices_array = np.array(prices, dtype=float)
        if days_x is None:
            days_x = list(range(n_orig))
        x_array = np.array(days_x, dtype=float)
        
        # 1. 基础统计量
        current_actual = float(prices_array[-1])
        last_day = x_array[-1]
        avg_long = np.mean(prices_array)
        std_dev = np.std(prices_array)
        cv = (std_dev / avg_long * 100) if avg_long > 0 else 1.0
        
        # 2. 递归误差校准 (Recursive Error Calibration)
        # 模拟过去 3 个点的预测表现，决定权重
        w_trend = 0.5
        if n_orig >= 5:
            err_trend_sum = 0.0
            err_mr_sum = 0.0
            # 考察最后 3 个已知点
            for i in range(max(2, n_orig - 3), n_orig - 1):
                past_x = x_array[:i]
                past_y = prices_array[:i]
                target_y = prices_array[i]
                target_x = x_array[i]
                
                try:
                    # 简易趋势推算 (增加异常保护：防止同日多记录导致的奇异矩阵)
                    # 必须保证 past_x 中至少有两个不同的值才能拟合直线
                    if len(set(past_x)) >= 2:
                        m_p, c_p = np.polyfit(past_x, past_y, 1)
                        pred_trend_p = m_p * target_x + c_p
                    else:
                        pred_trend_p = np.mean(past_y)
                except Exception:
                    # 如果趋势拟合失败，回退到滑窗均值
                    pred_trend_p = np.mean(past_y)
                
                # 简易回归推算
                pred_mr_p = np.mean(past_y)
                
                err_trend_sum += abs(pred_trend_p - target_y)
                err_mr_sum += abs(pred_mr_p - target_y)
            
            # 分配权重：表现好的权重高
            total_err = err_trend_sum + err_mr_sum
            if total_err > 0:
                w_trend = 1.0 - (err_trend_sum / total_err)
                w_trend = max(0.2, min(0.8, w_trend))

        # 3. 周波探测 (Weekly Cycle Detection)
        cycle_impact = 1.0
        if n_orig >= 10:
            # 简化处理：看模 7 后的均值偏离
            weekdays = x_array % 7
            current_weekday = int(last_day % 7)
            target_weekday = int((last_day + 7) % 7)
            
            day_means = {}
            for d in range(7):
                mask = weekdays == d
                if np.sum(mask) >= 1:
                    day_means[d] = np.mean(prices_array[mask])
            
            if target_weekday in day_means and current_weekday in day_means:
                cycle_ratio = day_means[target_weekday] / day_means[current_weekday]
                if 0.95 <= cycle_ratio <= 1.05: # 显著性过滤
                    cycle_impact = cycle_ratio

        # 4. 行情环境分析 (Regime Detection)
        regime_strength = 0.5
        if n_orig >= 5:
            diffs = np.diff(prices_array[-6:])
            abs_sum = np.sum(np.abs(diffs))
            net_sum = np.abs(np.sum(diffs))
            regime_strength = net_sum / max(0.01, abs_sum)

        # 5. 模型集成推算
        try:
            # 初始化预测值为当前价格
            regression_forecast = current_actual
            m, c = 0.0, current_actual

            # A. 趋势模型 (仅在有足够不同日期的数据点时进行回归)
            # 计算唯一日期的数量
            unique_days = len(set(days_x))
            
            if n_orig >= 2 and unique_days >= 2:
                lambda_decay = 0.06
                weights = np.exp(-lambda_decay * (last_day - x_array))
                
                # 数值稳定性保护
                if np.all(weights < 1e-10):
                    weights = np.ones_like(weights)
                    
                W = np.diag(weights)
                X = np.vstack([x_array, np.ones(n_orig)]).T
                
                # 计算 XTWX
                XTWX = X.T @ W @ X
                # 检查 XTWX 是否有效 (不含 NaN/Inf) 并确保能够求逆
                if np.all(np.isfinite(XTWX)):
                    try:
                        # 使用 pinv 处理可能存在的数值不稳定性
                        beta = np.linalg.pinv(XTWX) @ (X.T @ W @ prices_array)
                        m, c = beta
                        regression_forecast = m * (last_day + 7) + c
                    except Exception:
                        # 如果求逆失败，回归默认值
                        pass
        except Exception as e:
            # 任何严重的计算异常均回退到当前价，绝不崩溃
            regression_forecast = current_actual
            m, c = 0.0, current_actual

        # B. 均值回归模型
        mr_forecast = avg_long * 0.4 + current_actual * 0.6

        # C. 融合与周期修正
        # 融合 REC 权重与 Regime 权重
        fusion_weight = (w_trend + regime_strength) / 2
        predicted_price = fusion_weight * regression_forecast + (1 - fusion_weight) * mr_forecast
        predicted_price *= cycle_impact

        # 6. 心理关口与引力锚定
        step = 5.0 if predicted_price < 500 else 10.0
        nearest_step = round(predicted_price / step) * step
        if abs(predicted_price - nearest_step) / step < 0.25:
            predicted_price = predicted_price * 0.9 + nearest_step * 0.1

        # 7. 活跃度校正 (Liquidity Bias)
        # 计算平均更新频率 (天)
        days_span = max(1.0, x_array[-1] - x_array[0])
        update_freq = days_span / n_orig
        
        # 8. 最终保护层
        predicted_price = max(current_actual * 0.8, min(current_actual * 1.2, predicted_price))
        
        # 9. 智能指标与建议
        rsi = 50.0
        if n_orig >= 4:
            rdiffs = np.diff(prices_array[-5:])
            ups = rdiffs[rdiffs > 0].sum() if len(rdiffs[rdiffs > 0]) > 0 else 0
            downs = abs(rdiffs[rdiffs < 0].sum()) if len(rdiffs[rdiffs < 0]) > 0 else 0.001
            rsi = 100 - (100 / (1 + ups / downs))

        confidence_score = (min(n_orig / 8 * 45, 45) + max(0, 30 - cv * 3) + max(0, (2 - update_freq) * 10))
        confidence_score *= (0.8 + 0.2 * regime_strength)
        confidence_score = min(max(confidence_score, 12), 98)

        # 建议生成
        buy_score = 66
        market_pace = "当前正处于周波平衡点。" if abs(cycle_impact - 1) < 0.01 else ("检测到周期性走强特征。" if cycle_impact > 1 else "正处周期性回踩压力区。")
        
        if last_purchase_price:
            pm = (predicted_price - float(last_purchase_price)) / float(last_purchase_price)
            if pm > 0.14: buy_score += 15
            elif pm < -0.02: buy_score -= 28

        forecast_pct = (predicted_price - current_actual) / current_actual if current_actual > 0 else 0
        if forecast_pct > 0.008:
            trend = TrendType.UP
            suggestion = f"{market_pace}行情节奏向好({forecast_pct*100:+.1f}%)。建议把握低位筹码。"
        elif forecast_pct < -0.008:
            trend = TrendType.DOWN
            suggestion = f"{market_pace}市场节奏转弱({forecast_pct*100:.1f}%)。建议谨慎持仓，规避回撤。"
        else:
            trend = TrendType.STABLE
            suggestion = f"行情进入极窄幅整固期。{market_pace}保持日常流转。 "

        res = {
            "predicted_price": float(round(predicted_price, 2)),
            "confidence_score": float(round(confidence_score, 1)),
            "trend": trend,
            "volatility": VolatilityLevel.LOW if cv < 1.8 else (VolatilityLevel.MEDIUM if cv < 5 else VolatilityLevel.HIGH),
            "price_diff": float(round(predicted_price - current_actual, 2)),
            "price_diff_percent": float(round(forecast_pct * 100, 2)),
            "suggestion": suggestion,
            "data_points": int(n_orig),
            "weekly_change_rate": float(m * 7 / current_actual) if current_actual > 0 else 0.0,
            "buy_score": int(round(max(0, min(100, buy_score)))),
            "support_price": float(np.min(prices_array)),
            "resistance_price": float(np.max(prices_array)),
            "strength_index": float(round(rsi, 1)),
            "risk_level": "极低风险" if cv < 1.5 else ("中风险" if cv < 6 else "高风险"),
            "avg_price": float(avg_long),
            "daily_change_pct": float(round(m / current_actual * 100, 3)) if current_actual > 0 else 0.0
        }

        # 最终安全检查：确保所有 float 值都是有限的，防止 JSON 序列化崩溃
        for k, v in res.items():
            if isinstance(v, float):
                if not np.isfinite(v):
                    res[k] = 0.0 if k != "confidence_score" else 15.0
        
        return res
    
    @classmethod
    def get_prediction(cls, db: Session, product_id: int, store_id: Optional[int] = None) -> Dict[str, Any]:
        """
        获取单个商品的预测 (Legacy wrapper)
        """
        results = cls.get_predictions_batch(db, [product_id], store_id=store_id)
        return results.get(product_id, {"error": "未找到商品或数据不足"})

    @classmethod
    def get_predictions_batch(cls, db: Session, product_ids: List[int], days: int = 90, store_id: Optional[int] = None) -> Dict[int, Dict[str, Any]]:
        """
        批量获取商品的预测信息
        解决 N+1 查询问题
        """
        if not product_ids:
            return {}

        try:
            # 1. 一次性查询所有商品基本信息
            products = db.query(Product).filter(Product.id.in_(product_ids)).all()
            product_map = {p.id: p for p in products}

            # 2. 获取所有商品的最后一次进货单价 (优化后的批量查询)
            from sqlalchemy import func
            lp_query = db.query(
                Purchase.product_id,
                func.max(Purchase.purchase_date).label("max_date")
            ).filter(Purchase.product_id.in_(product_ids), Purchase.status == "completed")
            
            if store_id:
                lp_query = lp_query.filter(Purchase.store_id == store_id)
                
            last_pur_subq = lp_query.group_by(Purchase.product_id).subquery()
            
            p_query = db.query(Purchase).join(
                last_pur_subq,
                (Purchase.product_id == last_pur_subq.c.product_id) & (Purchase.purchase_date == last_pur_subq.c.max_date)
            )
            
            if store_id:
                p_query = p_query.filter(Purchase.store_id == store_id)
                
            last_purchases = p_query.all()
            
            purchase_price_map = {lp.product_id: lp.purchase_price for lp in last_purchases}

            # 3. 一次性查询所有商品的价格记录
            start_date = date.today() - timedelta(days=days)
            query = db.query(PriceRecord).filter(
                PriceRecord.product_id.in_(product_ids),
                PriceRecord.record_date >= start_date
            )
            if store_id:
                query = query.filter(PriceRecord.store_id == store_id)
                
            records = query.order_by(PriceRecord.product_id, PriceRecord.record_date.asc()).all()

            # 按 product_id 分组记录
            records_by_product = {}
            for r in records:
                if r.product_id not in records_by_product:
                    records_by_product[r.product_id] = []
                records_by_product[r.product_id].append(r)

            results = {}
            for pid in product_ids:
                try:
                    product = product_map.get(pid)
                    if not product:
                        results[pid] = {"error": "商品不存在"}
                        continue

                    product_records = records_by_product.get(pid, [])
                    last_p_price = purchase_price_map.get(pid)

                    if not product_records:
                        # 深度优化：如果没有历史报价记录，使用最后一次进货价格作为预测基准
                        fallback_price = float(last_p_price) if last_p_price else float(product.wholesale_price or 0)
                        results[pid] = {
                            "product_id": pid,
                            "product_name": product.name,
                            "current_price": fallback_price,
                            "predicted_price": fallback_price,
                            "confidence_score": 30.0,
                            "trend": "stable",
                            "volatility": "low",
                            "price_diff": 0.0,
                            "price_diff_percent": 0.0,
                            "suggestion": "【数据不足】当前参考进货价。建议录入近期回收价以获得更准确趋势。",
                            "data_points": 0,
                            "buy_score": 60,
                            "history_prices": []
                        }
                        continue

                    prices = [float(r.price) for r in product_records]
                    dates = [r.record_date for r in product_records]
                    first_date = dates[0]
                    days_x = [(d - first_date).days for d in dates]
                    
                    current_price = prices[-1]
                
                    # 深度分析优化：增加移动平均线 (MA7)
                    history_prices = []
                    for i, r in enumerate(product_records):
                        # 获取最近 7 个点计算平均值
                        window = prices[max(0, i-6):i+1]
                        ma7 = sum(window) / len(window) if window else float(r.price)
                        history_prices.append({
                            "date": r.record_date.isoformat(),
                            "price": float(r.price),
                            "ma7": round(ma7, 2)
                        })

                    # 计算预测 (传入最后进货价)
                    last_p_price = purchase_price_map.get(pid)
                    prediction = cls.calculate_prediction(prices, days_x=days_x, last_purchase_price=last_p_price)

                    if "error" in prediction:
                        results[pid] = {
                            "product_id": pid,
                            "product_name": product.name,
                            "current_price": current_price,
                            "message": prediction["error"],
                            "data_points": prediction.get("data_points", 0),
                            "history_prices": history_prices
                        }
                    else:
                        results[pid] = {
                            "product_id": pid,
                            "product_name": product.name,
                            "current_price": current_price,
                            "predicted_price": prediction["predicted_price"],
                            "confidence_score": prediction["confidence_score"],
                            "trend": prediction["trend"].value if hasattr(prediction["trend"], "value") else prediction["trend"],
                            "volatility": prediction["volatility"].value if hasattr(prediction["volatility"], "value") else prediction["volatility"],
                            "price_diff": prediction["price_diff"],
                            "price_diff_percent": prediction["price_diff_percent"],
                            "suggestion": prediction["suggestion"],
                            "data_points": prediction["data_points"],
                            "daily_change_pct": prediction.get("daily_change_pct", 0),
                            "history_prices": history_prices,
                            "buy_score": prediction["buy_score"],
                            "support_price": prediction.get("support_price"),
                            "resistance_price": prediction.get("resistance_price"),
                            "strength_index": prediction.get("strength_index"),
                            "risk_level": prediction.get("risk_level"),
                            "avg_price": prediction.get("avg_price")
                        }
                except Exception as product_err:
                    print(f"Prediction failed for product {pid}: {str(product_err)}")
                    product_obj = product_map.get(pid)
                    results[pid] = {
                        "product_id": pid,
                        "product_name": product_obj.name if product_obj else f"Product {pid}",
                        "error": "预测计算异常",
                        "message": "该商品数据导致计算失败"
                    }

            return results
        except Exception as e:
            import traceback
            print(f"Batch prediction CRITICAL error: {str(e)}\n{traceback.format_exc()}")
            return {pid: {"error": f"批量预测服务崩溃: {str(e)}"} for pid in product_ids}
    
    @classmethod
    def save_prediction(cls, db: Session, product_id: int, prediction: Dict[str, Any], store_id: Optional[int] = None) -> Optional[PricePrediction]:
        """保存预测结果到数据库"""
        if "error" in prediction or "message" in prediction:
            return None
        
        today = date.today()
        expire_date = today + timedelta(days=7)
        
        # 删除旧的预测记录 (按商品 + 门店)
        db.query(PricePrediction).filter(
            PricePrediction.product_id == product_id,
            PricePrediction.store_id == store_id
        ).delete()
        
        record = PricePrediction(
            product_id=product_id,
            predicted_price=prediction["predicted_price"],
            confidence_score=prediction["confidence_score"],
            trend=TrendType(prediction["trend"]),
            volatility=VolatilityLevel(prediction["volatility"]),
            predict_date=today,
            expire_date=expire_date,
            store_id=store_id
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

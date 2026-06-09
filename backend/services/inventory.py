"""
库存服务模块
处理进货、回收、库存调整等逻辑
"""

from typing import List, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
import pandas as pd
from io import BytesIO
from decimal import Decimal

from models.product import Product
from models.inventory import Purchase, Recycle, InventoryAdjustment, AdjustType
from models.price import PriceRecord
from schemas.inventory import PurchaseCreate, RecycleCreate, InventoryOverview, InventoryAdjustCreate
from services.prediction import PredictionService


class InventoryService:
    """库存服务类"""
    
    # ============ 进货相关方法 ============
    
    @staticmethod
    def create_purchase(db: Session, purchase_data: PurchaseCreate) -> Purchase:
        """
        创建进货记录
        自动获取预测价格并计算预计收益
        """
        # 获取该门店对应的特定预测价格
        prediction = PredictionService.get_prediction(db, purchase_data.product_id, store_id=purchase_data.store_id)
        predicted_price = prediction.get("predicted_price")
        
        # 用户要求：如果没有价格记录（预测为空），显示进货价
        if predicted_price is None:
            predicted_price = purchase_data.purchase_price
        
        predicted_profit = (predicted_price - purchase_data.purchase_price) * purchase_data.quantity
        
        # 处理门店 ID, 若未提供则使用默认门店
        store_id = purchase_data.store_id
        if not store_id:
            from models.store import Store
            default_store = db.query(Store).filter(Store.is_default == True).first()
            if default_store:
                store_id = default_store.id
        
        purchase = Purchase(
            product_id=purchase_data.product_id,
            purchase_price=purchase_data.purchase_price,
            quantity=purchase_data.quantity,
            predicted_price=predicted_price,
            predicted_profit=predicted_profit,
            # 只有已完成状态才计入库存
            remaining_quantity=purchase_data.quantity if purchase_data.status == "completed" else 0,
            status=purchase_data.status,
            store_id=store_id,
            note=purchase_data.note
        )
        db.add(purchase)
        db.commit()
        db.refresh(purchase)
        return purchase
    
    @staticmethod
    def get_purchases(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        product_id: Optional[int] = None,
        store_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Tuple[List[Purchase], int, float]:
        """
        获取进货记录列表
        返回 (记录列表, 总数, 总金额)
        """
        query = db.query(Purchase)
        
        if product_id:
            query = query.filter(Purchase.product_id == product_id)
        
        if store_id is not None:
            if isinstance(store_id, list):
                query = query.filter(Purchase.store_id.in_(store_id))
            else:
                query = query.filter(Purchase.store_id == store_id)
        
        if start_date:
            query = query.filter(Purchase.purchase_date >= start_date)
        
        if end_date:
            query = query.filter(Purchase.purchase_date <= end_date)
        
        # 计算总金额的前置过滤
        amount_query = db.query(func.sum(Purchase.purchase_price * Purchase.quantity))
        if product_id: amount_query = amount_query.filter(Purchase.product_id == product_id)
        
        if store_id is not None:
            if isinstance(store_id, list):
                amount_query = amount_query.filter(Purchase.store_id.in_(store_id))
            else:
                amount_query = amount_query.filter(Purchase.store_id == store_id)
        if start_date: amount_query = amount_query.filter(Purchase.purchase_date >= start_date)
        if end_date: amount_query = amount_query.filter(Purchase.purchase_date <= end_date)
        
        total = query.count()
        
        # 取总金额
        total_amount = float(amount_query.scalar() or 0)
        
        # 分页
        offset = (page - 1) * page_size
        purchases = query.order_by(Purchase.purchase_date.desc()).offset(offset).limit(page_size).all()
        
        return purchases, total, total_amount

    @staticmethod
    def get_last_purchase_price(db: Session, product_id: int, store_id: Optional[int] = None) -> Optional[float]:
        """获取商品在本门店最后一次进货单价"""
        query = db.query(Purchase).filter(
            Purchase.product_id == product_id
        )
        if store_id:
            query = query.filter(Purchase.store_id == store_id)
            
        last_purchase = query.order_by(Purchase.purchase_date.desc(), Purchase.id.desc()).first()
        
        return float(last_purchase.purchase_price) if last_purchase else None

    @staticmethod
    def parse_order_html(html_content: str) -> List[dict]:
        """
        解析卷烟订货平台 HTML，兼容新旧两种页面结构。
        
        新版结构：
        - 商品行: div[name="out_dtl"] 或 div[name="in_dtl"]
        - 商品名: data-product_name 属性
        - 可用量(限量配额): data-limit_qty 属性  
        - 可订量: name="qty" 的 div 内容
        - 批发价: name="whole_sale_price" 的 div 内容
        
        旧版结构：
        - 商品名: <h4 class="ellipsis" title="xxx">
        - 可用量: name="lmtqty" 的 div
        - 批发价: name="whole_sale_price" 的 div
        """
        import re
        import logging
        logger = logging.getLogger(__name__)
        
        results = []
        print(f"[parse_order_html] HTML length: {len(html_content)}")
        
        # ===== 策略 A: 新版结构 - 基于 data 属性解析 =====
        # 提取所有商品行的 data 属性
        dtl_rows = re.findall(
            r'name="(?:out_dtl|in_dtl)"([^>]*)', 
            html_content
        )
        # 提取所有批发价 (与行一一对应)
        prices_all = re.findall(
            r'name="whole_sale_price"[^>]*>\s*([0-9.]+)', 
            html_content
        )
        # 提取所有可订量 (与行一一对应)
        qtys_all = re.findall(
            r'name="qty"[^>]*>\s*(\d+)', 
            html_content
        )
        
        print(f"[parse_order_html] 新版策略: dtl行={len(dtl_rows)}, price={len(prices_all)}, qty={len(qtys_all)}")
        
        if dtl_rows and len(dtl_rows) == len(prices_all) == len(qtys_all):
            # 新版 HTML 解析成功
            for i, attrs_str in enumerate(dtl_rows):
                try:
                    pn = re.search(r'data-product_name="([^"]*)"', attrs_str)
                    lq = re.search(r'data-limit_qty="([^"]*)"', attrs_str)
                    
                    name = pn.group(1).strip() if pn else ""
                    # 可用量 = data-limit_qty（配额限量）
                    limit_qty = int(lq.group(1)) if lq else 0
                    # 可订量 = name="qty" div 中的值
                    orderable_qty = int(qtys_all[i]) if i < len(qtys_all) else 0
                    price = float(prices_all[i]) if i < len(prices_all) else 0.0
                    
                    if not name:
                        continue
                    # 过滤：可用量必须 > 0
                    if limit_qty <= 0:
                        continue
                    if '雪茄' in name:
                        continue
                    if any(kw in name for kw in ['商店', '超市', '经营部', '便利店', '零售店']):
                        continue
                    
                    results.append({
                        "raw_name": name,
                        "purchase_price": price,
                        "quantity": limit_qty,        # 可用量（配额上限）
                        "orderable_qty": orderable_qty  # 可订量（实际可订）
                    })
                except Exception as e:
                    print(f"[parse_order_html] 解析第{i+1}行出错: {e}")
                    continue
            
            print(f"[parse_order_html] 新版策略结果: {len(results)} items")
        
        # ===== 策略 B: 旧版结构 - 兼容 lmtqty + h4 title =====
        if not results:
            print("[parse_order_html] 新版策略未命中，尝试旧版解析...")
            
            name_pattern = r'<h4 class="ellipsis" title="([^"]+)">'
            price_pattern = r'name="whole_sale_price"[^>]*>([0-9.]+)'
            qty_pattern = r'name="lmtqty"[^>]*>([0-9]+)'
            
            names = re.findall(name_pattern, html_content)
            prices_regex = re.findall(price_pattern, html_content)
            qtys_regex = re.findall(qty_pattern, html_content)
            
            print(f"[parse_order_html] 旧版策略: names={len(names)}, prices={len(prices_regex)}, qtys={len(qtys_regex)}")
            
            min_len = min(len(names), len(prices_regex), len(qtys_regex))
            for i in range(min_len):
                name = names[i].strip()
                try:
                    price = float(prices_regex[i])
                    # 默认 qty 是数据采集到的那个，如果以后有更多列再细分
                    val_qty = int(qtys_regex[i])
                except (ValueError, TypeError):
                    continue
                    
                if val_qty <= 0:
                    continue
                if '雪茄' in name:
                    continue
                if any(kw in name for kw in ['商店', '超市', '经营部', '便利店', '零售店']):
                    continue
                    
                results.append({
                    "raw_name": name,
                    "purchase_price": price,
                    "quantity": val_qty,    # 可用量
                    "orderable_qty": val_qty # 可订量
                })
            
            print(f"[parse_order_html] 旧版策略结果: {len(results)} items")
        
        # 按商品名称去重，保留第一条
        seen = set()
        final_results = []
        for r in results:
            key = r['raw_name']
            if key not in seen:
                seen.add(key)
                final_results.append(r)
        
        print(f"[parse_order_html] 最终去重后: {len(final_results)} items")
        return final_results

                
    @staticmethod
    def parse_swap_html(html_content: str) -> List[dict]:
        """
        解析卷烟订货平台 互换申请 HTML
        提取字段：换出商品、批发价(元)、可订量
        """
        from bs4 import BeautifulSoup
        import re
        
        print(f"--- SWAP PARSE START --- Content Length: {len(html_content)}")
        
        soup = BeautifulSoup(html_content, 'html.parser')
        results = []
        
        # 1. 针对截图所示的自定义 Grid 布局进行解析 (最高优先级)
        # 提取需求：只要“换出申请”的数据，“换入申请”下面的不要
        
        # 寻找“换出申请”专属容器
        out_container = soup.find('div', id='buy_exchange_out_content')
        if out_container:
            print("DEBUG: Found specific 'Swap Out' container (#buy_exchange_out_content)")
            grid_rows = out_container.find_all('div', class_=re.compile(r'buy_exchange_grid_row'))
        else:
            # 如果没找到 ID 容器，寻找所有行，但排除掉处于“换入”区域的行
            all_rows = soup.find_all('div', class_=re.compile(r'buy_exchange_grid_row'))
            grid_rows = []
            for row in all_rows:
                # 检查父元素是否有“换入”标识
                parent_text = ""
                p = row.parent
                while p and p.name != 'body' and len(parent_text) < 100:
                    parent_text += p.get_text()
                    p = p.parent
                if '换入' in parent_text and '换出' not in parent_text:
                    continue
                grid_rows.append(row)
        
        print(f"DEBUG: Found {len(grid_rows)} valid grid rows after filtering out 'Swap In'")
        
        for row in grid_rows:
            try:
                # 获取名称：优先从 data 属性获取，否则找第一个列
                name = row.get('data-product_name') or row.get('product_name')
                if not name:
                    name_col = row.find('div', class_=re.compile(r'product_name'))
                    if name_col: name = name_col.get_text(strip=True)
                
                # 如果还是没找到，提取第一个没有特殊 name 的 col
                if not name:
                    cols = row.find_all('div', class_=re.compile(r'row_col'))
                    if cols: name = cols[0].get_text(strip=True)
                
                if not name or len(name) < 2: continue
                
                # 获取价格：寻找 name="whole_sale_price" 的子元素
                price_col = row.find('div', attrs={"name": "whole_sale_price"})
                price = 0.0
                if price_col:
                    p_txt = price_col.get_text(strip=True).replace(',', '')
                    m = re.search(r'[0-9.]+', p_txt)
                    if m: price = float(m.group())
                
                # 获取数量 (可订量)：寻找 name="qty" 的子元素 (对应界面第三列)
                qty_col = row.find('div', attrs={"name": "qty"})
                qty = 0
                if qty_col:
                    q_txt = qty_col.get_text(strip=True).replace(',', '')
                    m = re.search(r'[0-9]+', q_txt)
                    if m: qty = int(m.group())

                # 获取可用量 (限量配额)：寻找 data-limit_qty 或 name="lmtqty"
                limit_qty = row.get('data-limit_qty')
                if not limit_qty:
                    lmt_col = row.find('div', attrs={"name": "lmtqty"})
                    if lmt_col:
                        l_txt = lmt_col.get_text(strip=True).replace(',', '')
                        m = re.search(r'[0-9]+', l_txt)
                        if m: limit_qty = int(m.group())
                
                # 回退：如果没找到可用量，则使用可订量作为可用量
                if limit_qty is None:
                    limit_qty = qty
                else:
                    limit_qty = int(limit_qty)
                
                if name:
                    results.append({
                        "raw_name": name,
                        "purchase_price": price,
                        "quantity": limit_qty,     # 可用量
                        "orderable_qty": qty       # 可订量
                    })
            except Exception as e:
                print(f"DEBUG: Error parsing grid row: {e}")
                continue
        
        if results:
            print(f"DEBUG: Successfully parsed {len(results)} items from Grid layout")
            # 去重
            final_list = []
            seen = set()
            for item in results:
                if item['raw_name'] not in seen:
                    final_list.append(item)
                    seen.add(item['raw_name'])
            return final_list

        # 2. 如果 Grid 布局没有结果，回退到原有的表格解析逻辑
        print("DEBUG: Grid layout not found or empty, trying Table scan...")
        # ... 原有的表格扫描逻辑 ...
        tables = soup.find_all('table')
        for t_idx, table in enumerate(tables):
            table_text = table.get_text()
            # 必须包含换出/品种等关键词，且不能是换入表格
            if '换入' in table_text and '换出' not in table_text:
                continue
            if not any(kw in table_text for kw in ['换出', '品种', '批发价', '可订', '商品']):
                continue
            
            rows = table.find_all('tr')
            if not rows: continue
            
            headers = []
            header_row_idx = -1
            for r_idx, row in enumerate(rows[:5]):
                cells = row.find_all(['td', 'th'])
                texts = [c.get_text(strip=True) for c in cells]
                if any(kw in "".join(texts) for kw in ['商品', '品种', '批发', '可订', '单价']):
                    headers = texts
                    header_row_idx = r_idx
                    break
            
                if header_row_idx != -1:
                    name_idx, price_idx, qty_idx, limit_qty_idx = -1, -1, -1, -1
                    for i, h in enumerate(headers):
                        h_lower = h.lower()
                        # 品名列
                        if any(kw in h_lower for kw in ['品名', '名称', '商品']):
                            if name_idx == -1: name_idx = i
                        # 价格列
                        if '批发' in h_lower:
                            price_idx = i
                        elif any(kw in h_lower for kw in ['单价', '价格', '单位价格']) and price_idx == -1:
                            price_idx = i
                        # 数量列 (可订量)：针对实际可以订购的量
                        if any(kw in h_lower for kw in ['可订', '换出', '订单量']):
                            if qty_idx == -1: qty_idx = i
                        # 限量列 (可用量)：针对总的配额上限
                        if any(kw in h_lower for kw in ['可用', '限额', '限量', '总量', '可用额']):
                            if limit_qty_idx == -1: limit_qty_idx = i
                    
                    if name_idx == -1: name_idx = 0
                    
                    for r_idx in range(header_row_idx + 1, len(rows)):
                        cells = rows[r_idx].find_all(['td', 'th'])
                        if len(cells) < 2: continue
                        try:
                            name = cells[name_idx].get_text(strip=True) if name_idx < len(cells) else ""
                            if not name or len(name) < 2: continue
                            
                            price, qty, limit_qty = 0.0, 0, 0
                            # 找价格
                            if price_idx != -1 and price_idx < len(cells):
                                p_txt = cells[price_idx].get_text(strip=True).replace(',', '')
                                m = re.search(r'[0-9.]+', p_txt)
                                if m: price = float(m.group())
                            
                            # 找可订量
                            if qty_idx != -1 and qty_idx < len(cells):
                                q_txt = cells[qty_idx].get_text(strip=True).replace(',', '')
                                m = re.search(r'[0-9]+', q_txt)
                                if m: qty = int(m.group())
                            
                            # 找可用量
                            if limit_qty_idx != -1 and limit_qty_idx < len(cells):
                                l_txt = cells[limit_qty_idx].get_text(strip=True).replace(',', '')
                                m = re.search(r'[0-9]+', l_txt)
                                if m: limit_qty = int(m.group())
                            else:
                                limit_qty = qty
                                
                            if name:
                                results.append({
                                    "raw_name": name, 
                                    "purchase_price": price, 
                                    "quantity": limit_qty,
                                    "orderable_qty": qty
                                })
                        except: continue

        # 3. 兜底逻辑：全文本 tr 扫描
        if not results:
            print("DEBUG: Table scan empty, trying all TR scan...")
            all_tr = soup.find_all('tr')
            for tr in all_tr:
                cells = tr.find_all(['td', 'th'])
                if len(cells) < 3: continue
                texts = [c.get_text(strip=True) for c in cells]
                name = texts[0]
                if len(name) < 3 or not any('\u4e00' <= char <= '\u9fff' for char in name): continue
                row_price, row_qty = 0.0, 0
                for t in texts[1:]:
                    t_c = t.replace(',', '')
                    if '.' in t_c and re.match(r'^[0-9.]+$', t_c): row_price = float(t_c)
                    elif t_c.isdigit(): row_qty = int(t_c)
                if name:
                    results.append({
                        "raw_name": name, 
                        "purchase_price": row_price, 
                        "quantity": row_qty,
                        "orderable_qty": row_qty
                    })

        # 去重
        final_list = []
        seen = set()
        for item in results:
            if item['raw_name'] not in seen:
                final_list.append(item)
                seen.add(item['raw_name'])
        
        print(f"--- SWAP PARSE END --- Found {len(final_list)} results")
        return final_list
    
    @staticmethod
    def import_purchases_from_excel(db: Session, file_content: bytes) -> Tuple[int, List[str]]:
        """
        从 Excel 导入进货记录
        期望列：商品名称/商品编号, 进货价, 数量
        """
        errors = []
        success_count = 0
        
        try:
            df = pd.read_excel(BytesIO(file_content))
            
            for idx, row in df.iterrows():
                line_num = idx + 2
                
                # 尝试通过商品名称或编号找到商品
                product_name = str(row.get("商品名称", row.get("商品名", ""))).strip()
                product_code = str(row.get("商品编号", row.get("编号", ""))).strip()
                
                product = None
                if product_code:
                    product_query = db.query(Product).filter(Product.code == product_code)
                    if store_id: product_query = product_query.filter(Product.store_id == store_id)
                    product = product_query.first()
                if not product and product_name:
                    product_query = db.query(Product).filter(Product.name == product_name)
                    if store_id: product_query = product_query.filter(Product.store_id == store_id)
                    product = product_query.first()
                
                if not product:
                    errors.append(f"第{line_num}行: 未找到商品 {product_name or product_code}")
                    continue
                
                try:
                    purchase_price = float(row.get("进货价", row.get("单价", 0)))
                    quantity = int(row.get("数量", 0))
                except (ValueError, TypeError):
                    errors.append(f"第{line_num}行: 价格或数量格式错误")
                    continue
                
                if purchase_price <= 0 or quantity < 0:
                    errors.append(f"第{line_num}行: 价格必须大于0且数量不能小于0")
                    continue
                
                # 创建进货记录
                purchase_data = PurchaseCreate(
                    product_id=product.id,
                    purchase_price=purchase_price,
                    quantity=quantity,
                    note=str(row.get("备注", "")) if pd.notna(row.get("备注")) else None
                )
                InventoryService.create_purchase(db, purchase_data)
                success_count += 1
            
            return success_count, errors
            
        except Exception as e:
            db.rollback()
            return 0, [f"Excel 解析错误: {str(e)}"]
    
    # ============ 回收相关方法 ============
    
    @staticmethod
    def get_product_stock(db: Session, product_id: int, store_id: Optional[int] = None) -> int:
        """获取商品当前库存数量"""
        query = db.query(
            func.sum(Purchase.remaining_quantity)
        ).filter(
            Purchase.product_id == product_id,
            Purchase.remaining_quantity > 0
        )
        if store_id is not None:
            if isinstance(store_id, list):
                query = query.filter(Purchase.store_id.in_(store_id))
            else:
                query = query.filter(Purchase.store_id == store_id)
        result = query.scalar()
        return int(result or 0)
    
    @staticmethod
    def create_recycle(db: Session, recycle_data: RecycleCreate) -> Tuple[Optional[Recycle], str]:
        """
        创建回收记录
        使用 FIFO 成本核算
        返回 (回收记录, 错误信息)
        """
        # 处理门店 ID, 若未提供则使用默认门店
        store_id = recycle_data.store_id
        if not store_id:
            from models.store import Store
            default_store = db.query(Store).filter(Store.is_default == True).first()
            if default_store:
                store_id = default_store.id

        # 检查库存
        current_stock = InventoryService.get_product_stock(db, recycle_data.product_id, store_id=store_id)
        if current_stock < recycle_data.quantity:
            return None, f"库存不足，当前库存: {current_stock}"
        
        # FIFO 成本核算：按进货时间顺序扣减库存
        remaining_to_recycle = recycle_data.quantity
        total_cost = Decimal(0)
        
        # 获取该商品所有有剩余库存的进货记录（按时间升序）
        query = db.query(Purchase).filter(
            Purchase.product_id == recycle_data.product_id,
            Purchase.remaining_quantity > 0
        )
        if store_id:
            query = query.filter(Purchase.store_id == store_id)
            
        purchases = query.order_by(Purchase.purchase_date.asc()).all()
        
        for purchase in purchases:
            if remaining_to_recycle <= 0:
                break
            
            # 计算从这批进货中扣减的数量
            deduct_qty = min(purchase.remaining_quantity, remaining_to_recycle)
            
            # 累加成本
            total_cost += Decimal(str(purchase.purchase_price)) * deduct_qty
            
            # 更新剩余数量
            purchase.remaining_quantity -= deduct_qty
            remaining_to_recycle -= deduct_qty
        
        # 计算平均成本价
        cost_price = float(total_cost / recycle_data.quantity)
        
        # 计算实际收益
        actual_profit = (recycle_data.recycle_price - cost_price) * recycle_data.quantity
        
        # 创建回收记录
        recycle = Recycle(
            product_id=recycle_data.product_id,
            recycle_price=recycle_data.recycle_price,
            quantity=recycle_data.quantity,
            cost_price=cost_price,
            actual_profit=actual_profit,
            store_id=store_id,
            note=recycle_data.note
        )
        db.add(recycle)
        db.commit()
        db.refresh(recycle)
        
        return recycle, ""
    
    @staticmethod
    def get_recycles(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        product_id: Optional[int] = None,
        store_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Tuple[List[Recycle], int]:
        """获取回收记录列表"""
        query = db.query(Recycle)
        
        if product_id:
            query = query.filter(Recycle.product_id == product_id)
        
        if store_id is not None:
            if isinstance(store_id, list):
                query = query.filter(Recycle.store_id.in_(store_id))
            else:
                query = query.filter(Recycle.store_id == store_id)
        
        if start_date:
            query = query.filter(Recycle.recycle_date >= start_date)
        
        if end_date:
            query = query.filter(Recycle.recycle_date <= end_date)
        
        total = query.count()
        
        offset = (page - 1) * page_size
        recycles = query.order_by(Recycle.recycle_date.desc()).offset(offset).limit(page_size).all()
        
        return recycles, total
    
    @staticmethod
    def _restore_inventory(db: Session, product_id: int, quantity: int):
        """
        内部方法：恢复库存（用于撤回/修改回收记录）
        按进货时间倒序恢复（优先填充最后一次被扣减的批次）
        """
        purchases = db.query(Purchase).filter(
            Purchase.product_id == product_id
        ).order_by(Purchase.purchase_date.desc()).all()
        
        remaining_to_restore = quantity
        for p in purchases:
            if remaining_to_restore <= 0:
                break
            
            can_restore = p.quantity - p.remaining_quantity
            if can_restore > 0:
                restore_amount = min(can_restore, remaining_to_restore)
                p.remaining_quantity += restore_amount
                remaining_to_restore -= restore_amount

    @staticmethod
    def delete_recycle(db: Session, recycle_id: int) -> Tuple[bool, str]:
        """删除回收记录并恢复库存"""
        recycle = db.query(Recycle).filter(Recycle.id == recycle_id).first()
        if not recycle:
            return False, "记录不存在"
        
        # 恢复库存
        InventoryService._restore_inventory(db, recycle.product_id, recycle.quantity)
        
        # 删除记录
        db.delete(recycle)
        db.commit()
        return True, "成功删除"

    # ============ 库存统计相关方法 ============
    
    @staticmethod
    def get_inventory_overview(db: Session, store_id: Optional[int] = None) -> InventoryOverview:
        """
        获取单门店库存总览
        """
        return InventoryService.get_inventory_overview_multi(db, [store_id] if store_id is not None else None)

    @staticmethod
    def get_inventory_overview_multi(db: Session, store_ids: Optional[List[int]] = None) -> InventoryOverview:
        """
        获取多门店（或全部）库存总览
        """
        from sqlalchemy.orm import aliased
        from sqlalchemy import func
        from models.price import PricePrediction, PriceRecord
        
        # 1. 有库存品种数（库存 > 0 的 SKU 数）
        sku_query = db.query(
            func.count(func.distinct(Purchase.product_id))
        ).filter(
            Purchase.remaining_quantity > 0
        )
        if store_ids is not None:
            sku_query = sku_query.filter(Purchase.store_id.in_(store_ids))
        sku_count = sku_query.scalar() or 0
        
        # 2. 剩余商品总数量
        qty_query = db.query(
            func.sum(Purchase.remaining_quantity)
        ).filter(
            Purchase.remaining_quantity > 0
        )
        if store_ids is not None:
            qty_query = qty_query.filter(Purchase.store_id.in_(store_ids))
        total_quantity = qty_query.scalar() or 0
        
        # 3. 近 30 日总收益
        thirty_days_ago = datetime.now() - timedelta(days=30)
        profit_query = db.query(
            func.sum(Recycle.actual_profit)
        ).filter(
            Recycle.recycle_date >= thirty_days_ago
        )
        if store_ids is not None:
            profit_query = profit_query.filter(Recycle.store_id.in_(store_ids))
        total_profit_30d = profit_query.scalar() or 0
        
        # 4. 总库存价值 (成本价)
        value_query = db.query(
            func.sum(Purchase.remaining_quantity * Purchase.purchase_price)
        ).filter(
            Purchase.remaining_quantity > 0
        )
        if store_ids is not None:
            value_query = value_query.filter(Purchase.store_id.in_(store_ids))
        total_stock_value = value_query.scalar() or 0
        
        # 5. 总预测价值
        latest_price_query = db.query(
            PriceRecord.product_id,
            func.max(PriceRecord.id).label("max_id")
        )
        if store_ids is not None:
            latest_price_query = latest_price_query.filter(PriceRecord.store_id.in_(store_ids))
            
        latest_price_id_sub = latest_price_query.group_by(PriceRecord.product_id).subquery()
        
        latest_prices_sub = db.query(
            PriceRecord.product_id,
            PriceRecord.price
        ).join(
            latest_price_id_sub,
            PriceRecord.id == latest_price_id_sub.c.max_id
        ).subquery()
        
        # 5. 总当前市值与 AI 预测价值 (使用左连接，缺失则回退到进货价)
        # 获取所有待预测商品的最新 AI 预测 (左连接版本)
        pred_sub = db.query(
            PricePrediction.product_id,
            PricePrediction.predicted_price,
            PricePrediction.store_id
        ).subquery()
        
        # 修正：全面计算逻辑
        overview_query = db.query(
            func.sum(Purchase.remaining_quantity * Purchase.purchase_price).label("cost"),
            func.sum(Purchase.remaining_quantity * func.coalesce(latest_prices_sub.c.price, Purchase.purchase_price)).label("market"),
            func.sum(Purchase.remaining_quantity * func.coalesce(pred_sub.c.predicted_price, Purchase.purchase_price)).label("predicted")
        ).outerjoin(
            latest_prices_sub, Purchase.product_id == latest_prices_sub.c.product_id
        ).outerjoin(
            pred_sub, (Purchase.product_id == pred_sub.c.product_id) & (Purchase.store_id == pred_sub.c.store_id)
        ).filter(
            Purchase.remaining_quantity > 0
        )
        
        if store_ids is not None:
            overview_query = overview_query.filter(Purchase.store_id.in_(store_ids))
            
        vals = overview_query.first()
        
        total_stock_value = vals.cost or 0
        total_market_value = vals.market or 0
        total_predicted_value = vals.predicted or 0

        return InventoryOverview(
            sku_count=int(sku_count),
            total_quantity=int(total_quantity),
            total_profit_30d=float(total_profit_30d),
            total_stock_value=float(total_stock_value),
            total_market_value=float(total_market_value),
            total_predicted_value=float(total_predicted_value),
            total_current_profit=float(total_market_value - total_stock_value)
        )
    
    @staticmethod
    def get_inventory_list(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        store_id: Optional[int] = None
    ) -> Tuple[List[dict], int]:
        """
        获取库存列表（按商品分组）
        """
        from models.product import Product
        from sqlalchemy import or_

        # 查询有库存的商品
        subquery_query = db.query(
            Purchase.product_id,
            func.sum(Purchase.remaining_quantity).label("stock_quantity"),
            func.sum(Purchase.remaining_quantity * Purchase.purchase_price).label("stock_value")
        ).filter(
            Purchase.remaining_quantity > 0
        )
        
        if store_id:
            subquery_query = subquery_query.filter(Purchase.store_id == store_id)
        
        subquery = subquery_query.group_by(Purchase.product_id).subquery()
        
        # 获取每个商品的最新价格记录 ID
        latest_price_query = db.query(
            PriceRecord.product_id,
            func.max(PriceRecord.id).label("max_id")
        )
        if store_id:
            latest_price_query = latest_price_query.filter(PriceRecord.store_id == store_id)
        
        latest_price_id_sub = latest_price_query.group_by(PriceRecord.product_id).subquery()
        
        # 获取最新价格
        latest_prices_sub = db.query(
            PriceRecord.product_id,
            PriceRecord.price
        ).join(
            latest_price_id_sub,
            PriceRecord.id == latest_price_id_sub.c.max_id
        ).subquery()
        
        query = db.query(
            Product,
            subquery.c.stock_quantity,
            subquery.c.stock_value,
            latest_prices_sub.c.price.label("market_price")
        ).join(
            subquery, Product.id == subquery.c.product_id
        ).outerjoin(
            latest_prices_sub, Product.id == latest_prices_sub.c.product_id
        )

        if search:
            query = query.filter(
                or_(
                    Product.name.ilike(f"%{search}%"),
                    Product.code.ilike(f"%{search}%")
                )
            )
        
        total = query.count()
        
        offset = (page - 1) * page_size
        results = query.offset(offset).limit(page_size).all()
        
        inventory_list = []
        # 批量获取本页商品 ID
        product_ids = [p[0].id for p in results]
        
        # 批量获取本页商品的 AI 预测 (实时计算，确保准确率)
        from services.prediction import PredictionService
        predictions_map = PredictionService.get_predictions_batch(db, product_ids, store_id=store_id)

        # 批量获取门店售价
        store_prices = {}
        if store_id:
            from services.store import StoreService
            store_prices = StoreService.get_store_product_prices_map(db, store_id, product_ids)

        for product, stock_quantity, stock_value, market_price in results:
            q = int(stock_quantity or 0)
            sv = float(stock_value or 0)
            unit_cost = (sv / q) if q > 0 else 0.0
            
            # 从实时计算的 Map 中获取预测价
            prediction = predictions_map.get(product.id, {})
            
            # 优先级：市场价 > 进货成本 (or 处理 0.0)
            mp = float(market_price) if market_price else unit_cost
            
            # 优先级：预测价 > 进货成本 (or 处理 0.0)
            pp = float(prediction.get("predicted_price")) if prediction.get("predicted_price") else unit_cost
            
            mv = q * mp
            pv = q * pp
            
            # 获取门店特定价格，如果没有则使用产品标准售价
            store_selling_price = store_prices.get(product.id)
            
            inventory_list.append({
                "product_id": product.id,
                "product_code": product.code,
                "product_name": product.name,
                "category_name": product.category.name if product.category else None,
                "stock_quantity": q,
                "stock_value": sv,
                "market_price": mp,
                "market_value": mv,
                "predicted_price": pp,
                "predicted_value": pv,
                "stock_profit": mv - sv,
                "selling_price": float(product.selling_price or 0),
                "store_selling_price": float(store_selling_price) if store_selling_price is not None else None
            })
        
        return inventory_list, total

    @staticmethod
    def get_replenish_list(db: Session, store_id: Optional[int] = None) -> List[dict]:
        """
        获取补货建议列表（包含所有启用商品及当前库存）
        """
        # 查询所有有库存记录的商品及其总量
        subquery_query = db.query(
            Purchase.product_id,
            func.sum(Purchase.remaining_quantity).label("stock_quantity")
        ).filter(
            Purchase.remaining_quantity > 0
        )
        if store_id:
            subquery_query = subquery_query.filter(Purchase.store_id == store_id)
        subquery = subquery_query.group_by(Purchase.product_id).subquery()
        
        # 获取每个商品的最新价格记录 ID
        latest_price_id_sub = db.query(
            PriceRecord.product_id,
            func.max(PriceRecord.id).label("max_id")
        ).group_by(PriceRecord.product_id).subquery()
        
        # 获取最新价格和预测
        # 与 PricePrediction 关联获取预测价
        from models.price import PricePrediction
        
        query = db.query(
            Product,
            subquery.c.stock_quantity,
            PricePrediction.predicted_price,
            PriceRecord.price.label("current_price")
        ).outerjoin(
            subquery, Product.id == subquery.c.product_id
        ).outerjoin(
            PricePrediction, (Product.id == PricePrediction.product_id) & (Product.store_id == PricePrediction.store_id)
        ).outerjoin(
            latest_price_id_sub, Product.id == latest_price_id_sub.c.product_id
        ).outerjoin(
            PriceRecord, PriceRecord.id == latest_price_id_sub.c.max_id
        ).filter(Product.status == 1)
        
        if store_id:
            query = query.filter(Product.store_id == store_id)
        
        results = query.all()
        
        replenish_list = []
        for product, stock_quantity, predicted_price, current_price in results:
            replenish_list.append({
                "product_id": product.id,
                "product_code": product.code,
                "product_name": product.name,
                "stock_quantity": int(stock_quantity or 0),
                "current_price": float(current_price or 0),
                "predicted_price": float(predicted_price or 0)
            })
        
        return replenish_list
    
    # ============ 库存调整相关方法 ============
    
    @staticmethod
    def adjust_inventory(db: Session, adjust_data: InventoryAdjustCreate, operator: str = "system") -> Tuple[bool, str]:
        """
        手动调整库存
        返回 (是否成功, 消息)
        """
        # 处理门店 ID
        store_id = adjust_data.store_id
        if not store_id:
            from models.store import Store
            default_store = db.query(Store).filter(Store.is_default == True).first()
            if default_store:
                store_id = default_store.id

        product = db.query(Product).filter(Product.id == adjust_data.product_id).first()
        if not product:
            return False, "商品不存在"
        
        current_stock = InventoryService.get_product_stock(db, adjust_data.product_id, store_id=store_id)
        adjust_type = AdjustType(adjust_data.adjust_type)
        
        # 记录价格信息的备注
        price_note = ""
        if adjust_data.price is not None:
            price_note = f" [价格: {adjust_data.price}]"

        if adjust_type == AdjustType.ADD:
            # 增加库存
            purchase_price = 0
            if adjust_data.reason == "进货" and adjust_data.price is not None:
                purchase_price = adjust_data.price
            
            # 创建进货记录
            # 如果是"进货"原因，通过 create_purchase 可以自动计算预测收益
            if adjust_data.reason == "进货":
                InventoryService.create_purchase(db, PurchaseCreate(
                    product_id=adjust_data.product_id,
                    purchase_price=purchase_price,
                    quantity=adjust_data.quantity,
                    store_id=store_id, # Add store_id here
                    note=f"库存调整(进货): {adjust_data.note or ''}"
                ))
            else:
                purchase = Purchase(
                    product_id=adjust_data.product_id,
                    purchase_price=adjust_data.price or 0,
                    quantity=adjust_data.quantity,
                    remaining_quantity=adjust_data.quantity,
                    store_id=store_id,
                    note=f"库存调整({adjust_data.reason}): {adjust_data.note or ''}"
                )
                db.add(purchase)
            
        elif adjust_type == AdjustType.SUBTRACT:
            if current_stock < adjust_data.quantity:
                return False, f"当前库存 {current_stock} 不足以减少 {adjust_data.quantity}"
            
            if adjust_data.reason == "销售" and adjust_data.price is not None:
                # 调用回收逻辑 (包含 FIFO 和 利润计算)
                success_recycle, msg = InventoryService.create_recycle(db, RecycleCreate(
                    product_id=adjust_data.product_id,
                    recycle_price=adjust_data.price,
                    quantity=adjust_data.quantity,
                    store_id=store_id,
                    note=f"库存调整(销售): {adjust_data.note or ''}"
                ))
                if not success_recycle:
                    return False, msg
            else:
                # 普通减少：按 FIFO 扣减
                remaining = adjust_data.quantity
                query = db.query(Purchase).filter(
                    Purchase.product_id == adjust_data.product_id,
                    Purchase.remaining_quantity > 0
                )
                if store_id:
                    query = query.filter(Purchase.store_id == store_id)
                purchases = query.order_by(Purchase.purchase_date.asc()).all()
                
                for purchase in purchases:
                    if remaining <= 0:
                        break
                    deduct = min(purchase.remaining_quantity, remaining)
                    purchase.remaining_quantity -= deduct
                    remaining -= deduct
                
        elif adjust_type == AdjustType.SET:
            # 设置为指定值 (SET 暂不支持直接带价格逻辑，因为它可能是多笔合并调整)
            diff = adjust_data.quantity - current_stock
            if diff > 0:
                purchase = Purchase(
                    product_id=adjust_data.product_id,
                    purchase_price=0,
                    quantity=diff,
                    remaining_quantity=diff,
                    store_id=store_id,
                    note=f"库存调整: {adjust_data.reason}"
                )
                db.add(purchase)
            elif diff < 0:
                remaining = abs(diff)
                query = db.query(Purchase).filter(
                    Purchase.product_id == adjust_data.product_id,
                    Purchase.remaining_quantity > 0
                )
                if store_id:
                    query = query.filter(Purchase.store_id == store_id)
                purchases = query.order_by(Purchase.purchase_date.asc()).all()
                
                for purchase in purchases:
                    if remaining <= 0:
                        break
                    deduct = min(purchase.remaining_quantity, remaining)
                    purchase.remaining_quantity -= deduct
                    remaining -= deduct
        
        # 记录调整历史
        adjustment = InventoryAdjustment(
            product_id=adjust_data.product_id,
            adjust_type=adjust_type,
            quantity=adjust_data.quantity,
            reason=adjust_data.reason,
            note=(adjust_data.note or "") + price_note,
            operator=operator,
            store_id=store_id
        )
        db.add(adjustment)
        
        db.commit()
        return True, "调整成功"
    
    @staticmethod
    def get_adjustment_history(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        product_id: Optional[int] = None,
        store_id: Optional[int] = None
    ) -> Tuple[List[InventoryAdjustment], int]:
        """获取调整历史"""
        query = db.query(InventoryAdjustment)
        
        if product_id:
            query = query.filter(InventoryAdjustment.product_id == product_id)
        
        if store_id:
            query = query.filter(InventoryAdjustment.store_id == store_id)
        
        total = query.count()
        
        offset = (page - 1) * page_size
        adjustments = query.order_by(InventoryAdjustment.create_time.desc()).offset(offset).limit(page_size).all()
        
        return adjustments, total
    
    @staticmethod
    def get_product_stats(
        db: Session, 
        product_id: int, 
        days: int = 30, 
        store_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> dict:
        """
        获取单个商品的统计信息（默认最近30天）
        包括累计进货、累计回收、累计利润以及每日趋势
        """
        if not start_date:
            start_date = datetime.now() - timedelta(days=days)
        if not end_date:
            end_date = datetime.now()
        
        # 1. 进货统计
        p_query = db.query(
            func.sum(Purchase.quantity).label("total_qty"),
            func.sum(Purchase.purchase_price * Purchase.quantity).label("total_amount"),
            func.avg(Purchase.purchase_price).label("avg_price")
        ).filter(
            Purchase.product_id == product_id,
            Purchase.purchase_date >= start_date,
            Purchase.purchase_date <= end_date,
            Purchase.status == "completed"
        )
        if store_id:
            p_query = p_query.filter(Purchase.store_id == store_id)
        p_stats = p_query.first()
        
        # 2. 回收统计
        r_query = db.query(
            func.sum(Recycle.quantity).label("total_qty"),
            func.sum(Recycle.recycle_price * Recycle.quantity).label("total_amount"),
            func.sum(Recycle.actual_profit).label("total_profit"),
            func.avg(Recycle.recycle_price).label("avg_price")
        ).filter(
            Recycle.product_id == product_id,
            Recycle.recycle_date >= start_date,
            Recycle.recycle_date <= end_date
        )
        if store_id:
            r_query = r_query.filter(Recycle.store_id == store_id)
        r_stats = r_query.first()
        
        # 2.5 每日表现趋势 (旧逻辑恢复用于数据合并)
        perf_query = db.query(
            func.date(Recycle.recycle_date).label("date"),
            func.sum(Recycle.actual_profit).label("profit"),
            func.sum(Recycle.quantity).label("qty")
        ).filter(
            Recycle.product_id == product_id,
            Recycle.recycle_date >= start_date,
            Recycle.recycle_date <= end_date
        )
        if store_id:
            perf_query = perf_query.filter(Recycle.store_id == store_id)
        daily_perf = perf_query.group_by(func.date(Recycle.recycle_date)).order_by(func.date(Recycle.recycle_date)).all()
        
        # 3. 获取价格历史
        price_query = db.query(
            PriceRecord.record_date.label("date"),
            func.avg(PriceRecord.price).label("price")
        ).filter(
            PriceRecord.product_id == product_id,
            PriceRecord.record_date >= start_date,
            PriceRecord.record_date <= end_date
        )
        if store_id:
            price_query = price_query.filter(PriceRecord.store_id == store_id)
        price_history = price_query.group_by(PriceRecord.record_date).order_by(PriceRecord.record_date).all()
        
        # 4. 合并数据 (按日期对齐)
        daily_map = {}
        
        # 处理记录中的利润与数量
        profits = [float(d.profit or 0) for d in daily_perf]
        for i, d in enumerate(daily_perf):
            d_str = str(d.date)
            window_p = profits[max(0, i-6):i+1]
            ma7_profit = sum(window_p) / len(window_p) if window_p else 0
            daily_map[d_str] = {
                "date": d_str,
                "profit": float(d.profit or 0),
                "qty": int(d.qty or 0),
                "ma7_profit": round(ma7_profit, 2),
                "price": 0.0
            }
            
        # 合并行情价格
        for p in price_history:
            d_str = str(p.date)
            if d_str in daily_map:
                daily_map[d_str]["price"] = float(p.price or 0)
            else:
                daily_map[d_str] = {
                    "date": d_str,
                    "profit": 0.0,
                    "qty": 0,
                    "ma7_profit": 0.0,
                    "price": float(p.price or 0)
                }
        
        # 转换为列表并排序
        daily_data = sorted(daily_map.values(), key=lambda x: x["date"])

        # 4. 获取当前库存及预测信息 (实时动态数据)
        from services.prediction import PredictionService
        current_stock = InventoryService.get_product_stock(db, product_id, store_id=store_id)
        prediction = PredictionService.get_prediction(db, product_id, store_id=store_id)
        
        curr_price = prediction.get("current_price") or 0.0
        pred_price = prediction.get("predicted_price") or 0.0

        return {
            "summary": {
                "days": days,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "purchase_qty": int(p_stats.total_qty or 0),
                "purchase_amount": float(p_stats.total_amount or 0),
                "purchase_avg_price": float(p_stats.avg_price or 0),
                "recycle_qty": int(r_stats.total_qty or 0),
                "recycle_amount": float(r_stats.total_amount or 0),
                "recycle_profit": float(r_stats.total_profit or 0),
                "recycle_avg_price": float(r_stats.avg_price or 0),
                "max_daily_profit": max(profits) if profits else 0,
                # 新增指标
                "current_stock": current_stock,
                "current_price": curr_price,
                "stock_value_current": current_stock * curr_price,
                "predicted_price": pred_price,
                "stock_value_predicted": current_stock * pred_price,
                "daily_change_pct": prediction.get("daily_change_pct") or 0.0,
                "trend": prediction.get("trend"),
                # 深度趋势指标
                "support_price": prediction.get("support_price"),
                "resistance_price": prediction.get("resistance_price"),
                "strength_index": prediction.get("strength_index"),
                "risk_level": prediction.get("risk_level"),
                "avg_price_history": prediction.get("avg_price")
            },
            "daily": daily_data
        }

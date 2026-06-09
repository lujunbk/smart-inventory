<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { recycleApi, productApi } from '@/api'
import { useStoreStore } from '@/stores/store'
import { watch } from 'vue'

const storeStore = useStoreStore()
import { useProductFilter } from '@/composables/use-product-filter'
import * as XLSX from 'xlsx'
import { Plus, Search, Wallet, DataAnalysis, Goods, Clock, Monitor, EditPen, Download, Delete, Upload, TrendCharts, Warning } from '@element-plus/icons-vue'

interface RecycleOrder {
  order_id: string
  item_count: number
  total_quantity: number
  total_amount: number
  total_profit: number
  recycle_date: string
  note?: string
  first_product_name: string
}

interface OrderDetailItem {
  id: number
  product_id: number
  product_name: string
  product_code: string
  recycle_price: number
  quantity: number
  subtotal: number
  cost_price: number
  actual_profit: number
}

interface OrderDetail {
  order_id: string
  items: OrderDetailItem[]
  total_amount: number
  total_quantity: number
  total_profit: number
  item_count: number
  recycle_date: string
  note?: string
}

interface Product {
  id: number
  code: string
  name: string
  alias?: string
  stock_quantity: number
  current_price?: number
  predicted_price?: number
}

// 订单商品项
interface OrderItem {
  key: number
  product_id: number | undefined
  recycle_price: number | undefined
  quantity: number | undefined
  maxQuantity: number  // 该商品的库存上限
}

const loading = ref(false)
const orders = ref<RecycleOrder[]>([])
const total = ref(0)
const products = ref<Product[]>([])

// 商品搜索过滤
const { filteredProducts, handleFilter, handleVisibleChange, getProductLabel } = useProductFilter(products)

// 查询参数
const queryParams = reactive({
  page: 1,
  page_size: 20,
  product_id: undefined as number | undefined,
  year: new Date().getFullYear() // 默认当前年
})

// 年度统计数据
const annualStats = ref({
  total_profit: 0,
  total_amount: 0,
  sku_count: 0,
  total_qty: 0
})

const currentYear = new Date().getFullYear()
const years = computed(() => {
  const list = []
  for (let y = currentYear; y >= 2026; y--) {
    list.push(y)
  }
  return list
})

// 对话框
const dialogVisible = ref(false)
const submitting = ref(false)
const isEditing = ref(false)
const editingOrderId = ref('')

// 订单详情对话框
const detailDialogVisible = ref(false)
const detailLoading = ref(false)
const orderDetail = ref<OrderDetail | null>(null)

// 订单表单（支持多商品）
const orderNote = ref('')
const orderItems = ref<OrderItem[]>([])
let itemKeyCounter = 0

// 计算订单总金额（新订单）
const orderTotalAmount = computed(() => {
  return orderItems.value.reduce((sum, item) => {
    if (item.recycle_price && item.quantity) {
      return sum + item.recycle_price * item.quantity
    }
    return sum
  }, 0)
})

// 计算订单总数量（新订单）
const orderTotalQuantity = computed(() => {
  return orderItems.value.reduce((sum, item) => {
    return sum + (item.quantity || 0)
  }, 0)
})

onMounted(() => {
  loadOrders()
  loadStats()
  loadProducts()
})

watch(() => storeStore.currentStoreId, () => {
  loadOrders()
  loadStats()
  loadProducts()
})

// 监听年份变化
watch(() => queryParams.year, () => {
  queryParams.page = 1
  loadOrders()
  loadStats()
})

async function loadOrders() {
  loading.value = true
  try {
    const params: any = { 
      page: queryParams.page,
      page_size: queryParams.page_size,
      product_id: queryParams.product_id,
      store_id: storeStore.currentStoreId 
    }
    
    // 如果选了年份，设置起止时间
    if (queryParams.year) {
      params.start_date = `${queryParams.year}-01-01 00:00:00`
      params.end_date = `${queryParams.year}-12-31 23:59:59`
    }

    const res: any = await recycleApi.getOrders(params)
    orders.value = res.items || []
    total.value = res.total || 0
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  try {
    const params = { 
      year: queryParams.year,
      store_id: storeStore.currentStoreId 
    }
    const res: any = await recycleApi.getStats(params)
    annualStats.value = res
  } catch (error) {
    console.error(error)
  }
}

async function loadProducts() {
  try {
    const res: any = await productApi.getList({ page_size: 1000, store_id: storeStore.currentStoreId })
    products.value = res.items || []
  } catch (error) {
    console.error(error)
  }
}

function handleSearch() {
  queryParams.page = 1
  loadOrders()
  loadStats()
}

function handlePageChange(page: number) {
  queryParams.page = page
  loadOrders()
}

// ========== 订单详情 ==========

async function viewOrderDetail(order: RecycleOrder) {
  detailDialogVisible.value = true
  detailLoading.value = true
  orderDetail.value = null
  
  try {
    const res: any = await recycleApi.getOrderDetail(order.order_id)
    orderDetail.value = res
  } catch (error) {
    ElMessage.error('获取订单详情失败')
  } finally {
    detailLoading.value = false
  }
}

async function openEditDialog() {
  if (!orderDetail.value) return
  
  isEditing.value = true
  editingOrderId.value = orderDetail.value.order_id
  orderNote.value = orderDetail.value.note || ''
  
  // 填充商品项
  orderItems.value = orderDetail.value.items.map(item => {
    const product = products.value.find(p => p.id === item.product_id)
    return {
      key: ++itemKeyCounter,
      product_id: item.product_id,
      recycle_price: item.recycle_price,
      quantity: item.quantity,
      maxQuantity: (product?.stock_quantity || 0) + item.quantity // 编辑时库存上限 = 当前库存 + 本单已占用的
    }
  })
  
  detailDialogVisible.value = false
  dialogVisible.value = true
}

// ========== 订单管理 ==========

function openAddDialog() {
  isEditing.value = false
  editingOrderId.value = ''
  orderNote.value = ''
  orderItems.value = [createNewItem()]
  dialogVisible.value = true
}

function createNewItem(): OrderItem {
  return {
    key: ++itemKeyCounter,
    product_id: undefined,
    recycle_price: undefined,
    quantity: undefined,
    maxQuantity: 0
  }
}

function addOrderItem() {
  orderItems.value.push(createNewItem())
}

function removeOrderItem(index: number) {
  if (orderItems.value.length > 1) {
    orderItems.value.splice(index, 1)
  }
}

// 当选择商品时，更新库存上限
function onProductSelect(item: OrderItem) {
  if (item.product_id) {
    const product = products.value.find(p => p.id === item.product_id)
    item.maxQuantity = product?.stock_quantity || 0
    // 优先自动填写“当前价格”（最近一次记录的价格）
    if (product?.current_price) {
      item.recycle_price = product.current_price
    } else if (product?.predicted_price) {
      // 如果没有历史记录，则参考预测价格
      item.recycle_price = product.predicted_price
    }
    // 重置数量为 1 (如果之前没填)
    if (!item.quantity) {
      item.quantity = 1
    }
  } else {
    item.maxQuantity = 0
  }
}

/**
 * 获取可选商品列表
 * 过滤掉无库存的，保留当前已选的
 */
function getAvailableProducts(currentItem: OrderItem) {
  return filteredProducts.value.filter(p =>
    p.stock_quantity > 0 || p.id === currentItem.product_id
  )
}

async function handleSubmit() {
  // 验证
  const validItems = orderItems.value.filter(
    item => item.product_id && item.recycle_price && item.quantity
  )
  
  if (validItems.length === 0) {
    ElMessage.warning('请至少添加一个有效的商品')
    return
  }
  
  // 检查是否有未填写完整的项
  const incompleteItems = orderItems.value.filter(
    item => (item.product_id || item.recycle_price || item.quantity) && 
            !(item.product_id && item.recycle_price && item.quantity)
  )
  
  if (incompleteItems.length > 0) {
    ElMessage.warning('请填写完整商品信息，或删除未完成的行')
    return
  }
  
  // 检查库存
  for (const item of validItems) {
    if (item.quantity! > item.maxQuantity) {
      const product = products.value.find(p => p.id === item.product_id)
      ElMessage.error(`${product?.name} 库存不足，当前库存: ${item.maxQuantity}`)
      return
    }
  }
  
  submitting.value = true
  try {
    const data = {
      items: validItems.map(item => ({
        product_id: item.product_id!,
        recycle_price: item.recycle_price!,
        quantity: item.quantity!
      })),
      store_id: storeStore.currentStoreId,
      note: orderNote.value || undefined
    }

    if (isEditing.value) {
      await recycleApi.updateOrder(editingOrderId.value, data)
      ElMessage.success('订单修改成功')
    } else {
      const res: any = await recycleApi.createBatch(data)
      ElMessage.success(res.message || `成功创建 ${res.success_count} 条回收记录`)
    }
    
    dialogVisible.value = false
    loadOrders()
    loadProducts()  // 刷新库存
  } catch (error) {
    // 错误已处理
  } finally {
    submitting.value = false
  }
}

async function exportStatement(order: { order_id: string }) {
  try {
    const res: any = await recycleApi.getOrderDetail(order.order_id)
    const items = res.items || []
    
    // 准备 Excel 数据
    const exportData = items.map((item: any) => ({
      '商品名称': item.product_name,
      '商品编号': item.product_code,
      '回收单价': `¥${item.recycle_price.toFixed(2)}`,
      '数量': item.quantity,
      '小计': `¥${item.subtotal.toFixed(2)}`,
      '成本单价': `¥${item.cost_price.toFixed(2)}`,
      '实际利润': `¥${item.actual_profit.toFixed(2)}`
    }))
    
    // 添加合计行
    exportData.push({
      '商品名称': '合计',
      '商品编号': '-',
      '回收单价': '-',
      '数量': res.total_quantity,
      '小计': `¥${res.total_amount.toFixed(2)}`,
      '成本单价': '-',
      '实际利润': `¥${res.total_profit.toFixed(2)}`
    })
    
    const ws = XLSX.utils.json_to_sheet(exportData)
    const wb = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(wb, ws, '回收流水')
    XLSX.writeFile(wb, `回收流水_${order.order_id}.xlsx`)
    ElMessage.success('流水导出成功')
  } catch (error) {
    console.error(error)
    ElMessage.error('导出失败，请重试')
  }
}

function formatCurrency(num: number): string {
  return `¥${num.toLocaleString('zh-CN', { minimumFractionDigits: 2 })}`
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleString('zh-CN')
}

/**
 * 生成订单摘要描述
 */
function getOrderSummary(order: RecycleOrder): string {
  if (order.item_count === 1) {
    return order.first_product_name
  }
  return `${order.first_product_name} 等 ${order.item_count} 种商品`
}
</script>

<template>
  <div class="recycles-page">
    <div class="page-title-section">
      <div class="title-content">
        <h1>回收管理</h1>
        <p>监控商品回收流水、收益分析及订单详情</p>
      </div>
      <el-button type="primary" size="large" @click="openAddDialog" class="premium-add-btn">
        <el-icon><Plus /></el-icon> 新增回收订单
      </el-button>
    </div>
    
    <!-- 统计看板 -->
    <el-row :gutter="24" class="stat-row">
      <el-col :xs="24" :sm="12" :lg="8">
        <div class="stat-card-premium spending">
          <div class="stat-icon-wrapper">
            <el-icon><Wallet /></el-icon>
          </div>
          <div class="stat-main">
            <div class="stat-label-row">年度回收支出 ({{ queryParams.year }})</div>
            <div class="stat-value-row">
              <span class="value">¥{{ annualStats.total_amount.toLocaleString() }}</span>
              <span class="sub-value">{{ annualStats.total_qty.toLocaleString() }} 件</span>
            </div>
          </div>
        </div>
      </el-col>
      
      <el-col :xs="24" :sm="12" :lg="8">
        <div class="stat-card-premium profit">
          <div class="stat-icon-wrapper">
            <el-icon><DataAnalysis /></el-icon>
          </div>
          <div class="stat-main">
            <div class="stat-label-row">年度累计收益 / ROI</div>
            <div class="stat-value-row">
              <span :class="['value', annualStats.total_profit >= 0 ? 'up' : 'down']">¥{{ annualStats.total_profit.toLocaleString() }}</span>
              <span class="sub-value">{{ ((annualStats.total_profit / Math.max(annualStats.total_amount, 1)) * 100).toFixed(1) }}%</span>
            </div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :sm="12" :lg="8">
        <div class="stat-card-premium orders">
          <div class="stat-icon-wrapper">
            <el-icon><Goods /></el-icon>
          </div>
          <div class="stat-main">
            <div class="stat-label-row">涉及商品品种 / 总单数</div>
            <div class="stat-value-row">
              <span class="value">{{ annualStats.sku_count }}</span>
              <span class="sub-value">{{ total || 0 }} 笔订单</span>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 搜索筛选 -->
    <div class="search-card-refined">
      <el-form :inline="true" @submit.prevent="handleSearch" class="compact-form">
        <el-form-item label="对应年份">
          <el-select v-model="queryParams.year" style="width: 140px">
            <el-option v-for="y in years" :key="y" :label="`${y}年度`" :value="y" />
          </el-select>
        </el-form-item>
        <el-form-item label="商品名称">
          <el-select
            v-model="queryParams.product_id"
            placeholder="拼音、简拼或商品名搜索"
            filterable
            :filter-method="handleFilter"
            clearable
            style="width: 260px"
            @visible-change="handleVisibleChange"
          >
            <el-option
              v-for="p in filteredProducts"
              :key="p.id"
              :label="getProductLabel(p)"
              :value="p.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">搜索流水</el-button>
        </el-form-item>
      </el-form>
    </div>
    
    <!-- 订单列表 -->
    <div class="rich-list-container" v-loading="loading">
      <div v-for="order in orders" :key="order.order_id" class="recycle-order-card">
        <div :class="['accent-strip', order.total_profit >= 0 ? 'success' : 'danger']"></div>
        <div class="card-body">
          <div class="order-info-main">
            <div class="order-top">
              <h3 class="order-title">{{ getOrderSummary(order) }}</h3>
              <el-tag :type="order.total_profit >= 0 ? 'success' : 'danger'" size="small" effect="light" round>
                 {{ order.total_profit >= 0 ? '盈利单' : '亏损单' }}
              </el-tag>
            </div>

            <div class="order-meta-info">
              <div class="meta-box">
                <el-icon><Clock /></el-icon>
                <span>{{ formatDate(order.recycle_date) }}</span>
              </div>
              <div class="meta-box">
                <el-icon><Monitor /></el-icon>
                <code class="order-id">{{ order.order_id }}</code>
              </div>
              <div v-if="order.note" class="meta-box">
                <el-icon><EditPen /></el-icon>
                <span>{{ order.note }}</span>
              </div>
            </div>
          </div>

          <div class="order-stats-compact">
            <div class="compact-stat">
              <span class="label">品种/累计数量</span>
              <span class="value">{{ order.item_count }} / {{ order.total_quantity }}</span>
            </div>
            <div class="compact-stat">
              <span class="label">回收总额</span>
              <span class="value">¥{{ order.total_amount.toLocaleString() }}</span>
            </div>
            <div class="compact-stat">
              <span class="label">实际净收益</span>
              <span :class="['value', order.total_profit >= 0 ? 'profit-plus' : 'profit-minus']">
                 {{ order.total_profit >= 0 ? '+' : '' }}¥{{ order.total_profit.toLocaleString() }}
              </span>
            </div>
          </div>

          <div class="item-actions">
            <el-button type="primary" plain round @click="viewOrderDetail(order)">
              <el-icon><View /></el-icon> 查看详情
            </el-button>
            <el-button type="info" plain round @click="exportStatement(order)">
              <el-icon><Download /></el-icon> 导出单据
            </el-button>
          </div>
        </div>
      </div>

      <el-empty v-if="orders.length === 0" description="暂无回收流水记录" />
    </div>

    <el-pagination
      v-model:current-page="queryParams.page"
      :page-size="queryParams.page_size"
      :total="total"
      layout="total, prev, pager, next"
      @current-change="handlePageChange"
      style="margin-top: 40px; justify-content: center;"
    />

    <!-- 订单详情对话框 -->
    <el-dialog 
      v-model="detailDialogVisible" 
      title="回收订单业务详情" 
      width="1000px"
      class="premium-dialog"
      append-to-body
      destroy-on-close
    >
      <div v-loading="detailLoading" style="min-height: 480px">
        <template v-if="orderDetail">
          <!-- 订单玻璃拟态元数据 -->
          <div class="order-metadata-glass">
            <div class="meta-item">
              <span class="label">订单编号</span>
              <span class="value copyable">#{{ orderDetail.order_id }}</span>
            </div>
            <div class="meta-item">
              <span class="label">业务门店</span>
              <span class="value">{{ storeStore.currentStore?.name || '全局默认' }}</span>
            </div>
            <div class="meta-item">
              <span class="label">交单时间</span>
              <span class="value">{{ orderDetail.recycle_date ? formatDate(orderDetail.recycle_date) : '-' }}</span>
            </div>
            <div class="status-badge" :class="orderDetail.total_profit >= 0 ? 'up' : 'down'">
              <el-icon><TrendCharts v-if="orderDetail.total_profit >= 0" /><Warning v-else /></el-icon>
              {{ orderDetail.total_profit >= 0 ? '高盈利单' : '亏损风险单' }}
            </div>
          </div>

          <!-- 订单概要数据卡片 -->
          <el-row :gutter="16" class="detail-stats-grid">
            <el-col :span="6">
              <div class="glass-stat-card">
                <div class="icon-box blue"><Goods /></div>
                <div class="stat-info">
                  <div class="label">单据规模</div>
                  <div class="value">{{ orderDetail.item_count }} 种 / {{ orderDetail.total_quantity }} 件</div>
                </div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="glass-stat-card">
                <div class="icon-box orange"><Wallet /></div>
                <div class="stat-info">
                  <div class="label">总成交流水</div>
                  <div class="value">{{ formatCurrency(orderDetail.total_amount) }}</div>
                </div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="glass-stat-card highlight" :class="orderDetail.total_profit >= 0 ? 'up' : 'down'">
                <div class="icon-box"><DataAnalysis /></div>
                <div class="stat-info">
                  <div class="label">回收总净利</div>
                  <div class="value">{{ formatCurrency(orderDetail.total_profit) }}</div>
                </div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="glass-stat-card">
                <div class="icon-box purple"><Clock /></div>
                <div class="stat-info">
                  <div class="label">综合回报率</div>
                  <div class="value">{{ ((orderDetail.total_profit / orderDetail.total_amount) * 100).toFixed(1) }}%</div>
                </div>
              </div>
            </el-col>
          </el-row>
          
          <div class="premium-note-box" v-if="orderDetail.note">
             <el-icon><EditPen /></el-icon>
             <div class="note-content">
               <span class="note-label">业务备注：</span>
               <span class="note-text">{{ orderDetail.note }}</span>
             </div>
          </div>
          
          <div class="section-title-with-extra">
            <span class="title">回收商品收支明细</span>
            <el-tag effect="plain" type="info" size="small" round>{{ orderDetail.items.length }} 种</el-tag>
          </div>

          <el-table 
            :data="orderDetail.items" 
            border 
            class="detail-table premium-table"
            header-cell-class-name="table-header-cell"
          >
            <el-table-column type="index" label="#" width="50" align="center" />
            <el-table-column label="商品基本信息" min-width="220">
              <template #default="{ row }">
                <div class="product-cell-info">
                  <div class="name">{{ row.product_name }}</div>
                  <div class="code">{{ row.product_code }}</div>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="单价分析 (回收 | 成本)" width="200" align="center">
              <template #default="{ row }">
                <div class="price-stack">
                  <div class="price-item">
                    <span class="price-label">回收:</span>
                    <span class="price-val">¥{{ row.recycle_price.toLocaleString() }}</span>
                  </div>
                  <div class="price-item refs">
                    <span class="price-label">成本:</span>
                    <span class="price-val">¥{{ row.cost_price.toLocaleString() }}</span>
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="quantity" label="数量" width="90" align="center" />
            <el-table-column label="实际利税收益" width="160" align="right">
              <template #default="{ row }">
                <div class="profit-compare-cell">
                  <div class="profit-line" :class="row.actual_profit >= 0 ? 'up-text' : 'down-text'">
                    <span class="val">{{ row.actual_profit >= 0 ? '+' : '' }}¥{{ row.actual_profit.toLocaleString() }}</span>
                  </div>
                  <div class="profit-rate-badge">
                    ROI: {{ ((row.actual_profit / row.subtotal) * 100).toFixed(1) }}%
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="单项小计" width="120" align="right">
              <template #default="{ row }">
                <span class="subtotal-display">¥{{ row.subtotal.toLocaleString() }}</span>
              </template>
            </el-table-column>
          </el-table>
        </template>
        
        <el-empty v-else-if="!detailLoading" description="暂无订单详情数据" />
      </div>
      
      <template #footer>
        <div class="dialog-footer-actions">
          <div class="left">
            <el-button type="warning" plain @click="openEditDialog">
              <el-icon><EditPen /></el-icon>修改订单内容
            </el-button>
            <el-button type="info" plain @click="exportStatement(orderDetail!)">
              <el-icon><Upload /></el-icon>导出流水单
            </el-button>
          </div>
          <el-button @click="detailDialogVisible = false">关闭详情</el-button>
        </div>
      </template>
    </el-dialog>
    
    <!-- 新增/修改订单对话框 -->
    <el-dialog 
      v-model="dialogVisible" 
      :title="isEditing ? '修改回收订单' : '新增回收订单'" 
      width="850px"
      :close-on-click-modal="false"
      append-to-body
      destroy-on-close
    >
        <div class="form-header-premium">
          <el-form-item label="业务备注" label-width="80px">
            <el-input 
              v-model="orderNote" 
              placeholder="请输入单据备注，如：XX客户回收、调货入库等" 
              style="width: 480px"
              :prefix-icon="EditPen"
            />
          </el-form-item>
        </div>
        
        <div class="section-title-with-extra">
          <span class="title">回收商品明细核算</span>
          <el-button type="primary" size="small" @click="addOrderItem" class="add-item-btn">
            <el-icon><Plus /></el-icon> 增行商品
          </el-button>
        </div>
        
        <el-table 
          :data="orderItems" 
          border 
          class="detail-table order-entry-table"
          header-cell-class-name="table-header-cell"
        >
          <el-table-column type="index" label="#" width="50" align="center" />
          <el-table-column label="回收商品选择" min-width="240">
            <template #default="{ row }">
              <el-select 
                v-model="row.product_id" 
                filterable
                :filter-method="handleFilter"
                placeholder="搜索名称 / 编号 / 快速查找"
                style="width: 100%"
                @change="onProductSelect(row)"
                @visible-change="handleVisibleChange"
                size="default"
              >
                <el-option
                  v-for="p in getAvailableProducts(row)"
                  :key="p.id"
                  :label="getProductLabel(p, `(库:${p.stock_quantity})`)"
                  :value="p.id"
                  :disabled="p.stock_quantity <= 0"
                />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="库存余量" width="100" align="center">
            <template #default="{ row }">
              <el-tag v-if="row.maxQuantity > 0" type="info" effect="plain" round size="small">
                {{ row.maxQuantity }} 件
              </el-tag>
              <span v-else class="text-placeholder">无库存</span>
            </template>
          </el-table-column>
          <el-table-column label="回收单价" width="150" align="center">
            <template #default="{ row }">
              <el-input-number 
                v-model="row.recycle_price" 
                :min="0.01" :precision="2" :controls="false"
                class="premium-input-number"
                placeholder="0.00"
              />
            </template>
          </el-table-column>
          <el-table-column label="数量" width="110" align="center">
            <template #default="{ row }">
              <el-input-number 
                v-model="row.quantity" 
                :min="1" :max="row.maxQuantity > 0 ? row.maxQuantity : 1"
                :precision="0" :controls="false"
                :disabled="row.maxQuantity <= 0"
                class="premium-input-number"
              />
            </template>
          </el-table-column>
          <el-table-column label="单项成交额" width="130" align="right">
            <template #default="{ row }">
              <span v-if="row.recycle_price && row.quantity" class="subtotal-display">
                ¥{{ (row.recycle_price * row.quantity).toLocaleString() }}
              </span>
              <span v-else class="text-placeholder">-</span>
            </template>
          </el-table-column>
          <el-table-column label="" width="80" align="center">
            <template #default="{ $index }">
              <el-button type="danger" link :disabled="orderItems.length <= 1" @click="removeOrderItem($index)">
                <el-icon><Delete /></el-icon> 移除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        
        <div class="order-summary-footer-premium">
          <div class="summary-block info">
            <div class="summary-item">
              <span class="label">商品种类</span>
              <span class="value">{{ orderItems.length }} <small>种</small></span>
            </div>
            <div class="summary-item">
              <span class="label">回收总量</span>
              <span class="value">{{ orderTotalQuantity }} <small>件</small></span>
            </div>
          </div>
          <div class="summary-block finance highlight">
            <div class="summary-item">
              <span class="label">本次交易总计额</span>
              <span class="value main-price">{{ formatCurrency(orderTotalAmount) }}</span>
            </div>
          </div>
        </div>
      
      <template #footer>
        <div class="dialog-footer-refined">
          <el-button @click="dialogVisible = false" round>取消录入</el-button>
          <el-button 
            type="primary" 
            :loading="submitting" 
            @click="handleSubmit"
            class="premium-submit-btn"
            round
          >
            确认并提交回收单
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.recycles-page {
  padding: 0;
  background-color: var(--bg-color);
}

.page-title-section {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 32px;
}

.title-content h1 {
  font-size: 28px;
  font-weight: 850;
  color: var(--text-primary);
  margin: 0;
  letter-spacing: -1px;
  background: var(--primary-gradient);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.title-content p {
  color: var(--text-tertiary);
  margin: 4px 0 0 0;
  font-size: 14px;
}

/* 统计看板 - 极简主义精品 */
.stat-row {
  margin-bottom: 32px;
}

.stat-card-premium {
  background: rgba(255, 255, 255, 0.8);
  backdrop-filter: blur(20px);
  padding: 24px;
  border-radius: 24px;
  border: 1px solid rgba(255, 255, 255, 0.4);
  box-shadow: 0 12px 40px -12px rgba(0, 0, 0, 0.05);
  display: flex;
  align-items: center;
  gap: 20px;
  transition: all 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);
  height: 100%;
}

.stat-card-premium:hover {
  transform: translateY(-8px) scale(1.02);
  box-shadow: 0 24px 48px -12px rgba(99, 102, 241, 0.15);
  border-color: rgba(99, 102, 241, 0.2);
}

.stat-icon-wrapper {
  width: 56px;
  height: 56px;
  border-radius: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  box-shadow: inset 0 2px 4px rgba(255, 255, 255, 0.5);
}

.stat-main {
  flex: 1;
}

.stat-label-row {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: var(--text-tertiary);
  margin-bottom: 8px;
  font-weight: 600;
}

.stat-value-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.stat-card-premium .value {
  font-size: 26px;
  font-weight: 900;
  color: var(--text-primary);
  letter-spacing: -0.5px;
}

.stat-card-premium .sub-value {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-tertiary);
  background: #f1f5f9;
  padding: 2px 8px;
  border-radius: 10px;
}

.stat-card-premium.profit .stat-icon-wrapper { background: linear-gradient(135deg, #10b981 0%, #059669 100%); color: white; }
.stat-card-premium.spending .stat-icon-wrapper { background: linear-gradient(135deg, #6366f1 0%, #4f46e5 100%); color: white; }
.stat-card-premium.orders .stat-icon-wrapper { background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); color: white; }

/* 搜索增强 */
.search-card-refined {
  background: white;
  padding: 24px;
  border-radius: 20px;
  margin-bottom: 32px;
  border: 1px solid rgba(0, 0, 0, 0.04);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.02);
}

/* 列表卡片重塑 */
.rich-list-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.recycle-order-card {
  background: white;
  border-radius: 20px;
  padding: 0;
  display: flex;
  position: relative;
  overflow: hidden;
  border: 1px solid rgba(0, 0, 0, 0.03);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.03);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.recycle-order-card:hover {
  transform: translateX(6px);
  box-shadow: 8px 12px 30px rgba(0, 0, 0, 0.06);
  border-color: rgba(99, 102, 241, 0.2);
}

.accent-strip {
  width: 6px;
  flex-shrink: 0;
}
.accent-strip.success { background: linear-gradient(to bottom, #8b5cf6, #d946ef); } /* 盈利单用紫色调 */
.accent-strip.danger { background: linear-gradient(to bottom, #ef4444, #f87171); }

.card-body {
  flex: 1;
  padding: 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.order-info-main {
  flex: 1;
}

.order-top {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.order-title {
  font-size: 18px;
  font-weight: 800;
  color: var(--text-primary);
  margin: 0;
}

.order-meta-info {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  color: var(--text-tertiary);
  font-size: 13px;
}

.meta-box {
  display: flex;
  align-items: center;
  gap: 6px;
}

.meta-box .el-icon { font-size: 16px; }

.order-stats-compact {
  display: flex;
  gap: 40px;
  padding: 0 40px;
}

.compact-stat {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

.compact-stat .label {
  font-size: 12px;
  color: var(--text-tertiary);
  margin-bottom: 4px;
}

.compact-stat .value {
  font-size: 18px;
  font-weight: 800;
  color: var(--text-primary);
}

.compact-stat .value.profit-plus { color: #8b5cf6; }
.compact-stat .value.profit-minus { color: #ef4444; }

/* 对话框增强 */
:deep(.premium-dialog) {
  border-radius: 24px;
  overflow: hidden;
}

:deep(.premium-dialog .el-dialog__header) {
  margin: 0;
  padding: 24px 32px;
  background: #f8fafc;
  border-bottom: 1px solid #f1f5f9;
}

:deep(.premium-dialog .el-dialog__title) {
  font-weight: 800;
  color: #1e293b;
  font-size: 20px;
}

.order-metadata-glass {
  display: flex;
  align-items: center;
  gap: 32px;
  background: white;
  padding: 24px 32px;
  border-radius: 24px;
  margin-bottom: 24px;
  border: 1px solid #f1f5f9;
  position: relative;
  overflow: hidden;
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.02);
}

.order-metadata-glass::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 6px;
  background: linear-gradient(to bottom, #8b5cf6, #d946ef);
}

.glass-stat-card {
  background: white;
  border-radius: 20px;
  padding: 24px;
  display: flex;
  align-items: center;
  gap: 20px;
  border: 1px solid #f1f5f9;
  transition: all 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
}

.glass-stat-card:hover {
  transform: translateY(-6px) scale(1.02);
  box-shadow: 0 15px 35px rgba(0, 0, 0, 0.05);
  border-color: #e2e8f0;
}

.icon-circle {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
}

.icon-circle.blue { background: #eff6ff; color: #3b82f6; }
.icon-circle.orange { background: #fff7ed; color: #f97316; }
.icon-circle.purple { background: #f5f3ff; color: #8b5cf6; }

.subtotal-text {
  font-size: 15px;
  font-weight: 800;
  color: #1e293b;
}

.price-stack {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.price-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.price-label {
  font-size: 10px;
  font-weight: 700;
  color: #94a3b8;
  text-transform: uppercase;
  background: #f8fafc;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid #f1f5f9;
}

.price-val {
  font-size: 13px;
  font-weight: 800;
  color: #1e293b;
}

.price-item.refs {
  opacity: 0.8;
  margin-top: 2px;
}

.profit-compare-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-items: flex-end;
}

.profit-line .val {
  font-size: 14px;
  font-weight: 800;
}

.profit-rate-badge {
  font-size: 10px;
  font-weight: 700;
  color: #8b5cf6;
  background: #f5f3ff;
  padding: 1px 8px;
  border-radius: 10px;
}

.premium-table :deep(.el-table__row) {
  height: 72px;
}

/* 汇总页脚样式 */
.order-summary-footer-premium {
  margin-top: 24px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 20px;
  padding: 24px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 32px;
}

.summary-block { display: flex; gap: 40px; }
.summary-block.info { flex: 1; }
.summary-block.finance { flex: 1.5; justify-content: flex-end; }

.summary-item { display: flex; flex-direction: column; gap: 4px; }
.summary-item .label {
  font-size: 11px;
  font-weight: 700;
  color: #64748b;
  text-transform: uppercase;
}
.summary-item .value { font-size: 20px; font-weight: 800; color: #1e293b; }
.summary-item .value small { font-size: 12px; color: #94a3b8; margin-left: 2px; }

.main-price { font-size: 24px !important; color: #8b5cf6 !important; }

.finance.highlight {
  background: white;
  padding: 12px 24px;
  border-radius: 16px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.03);
}

/* 录入行通用样式 */
.premium-input-number { width: 100%; }
.premium-input-number :deep(.el-input__wrapper) {
  border-radius: 12px;
  background: #f1f5f9;
  box-shadow: none !important;
  border: 1px solid transparent;
}
.premium-input-number :deep(.el-input__wrapper.is-focus),
.premium-input-number :deep(.el-input__wrapper:hover) {
  background: white;
  border-color: #8b5cf6;
}

.subtotal-display { font-size: 16px; font-weight: 800; color: #1e293b; }
.text-placeholder { color: #cbd5e1; font-style: italic; }

.dialog-footer-refined {
  display: flex;
  justify-content: flex-end;
  gap: 16px;
  padding: 16px 32px 24px;
}

.section-title-with-extra {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 24px 0 16px;
}

.section-title-with-extra .title {
  font-size: 16px;
  font-weight: 800;
  color: #1e293b;
}

.form-header-premium {
  padding: 12px 0;
  border-bottom: 1px solid #f1f5f9;
  margin-bottom: 24px;
}

/* 按钮动画 */
.el-button {
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.el-button--primary:not(.is-plain) {
  box-shadow: 0 8px 16px -4px rgba(99, 102, 241, 0.4);
}

.el-button--primary:hover:not(.is-plain) {
  transform: translateY(-2px);
  box-shadow: 0 12px 20px -4px rgba(99, 102, 241, 0.5);
}
</style>

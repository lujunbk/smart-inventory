<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElLoading, ElMessageBox } from 'element-plus'
import { purchaseApi, productApi, priceApi } from '@/api'
import { useStoreStore } from '@/stores/store'
import { watch } from 'vue'
import * as XLSX from 'xlsx'

const storeStore = useStoreStore()
import { useProductFilter } from '@/composables/use-product-filter'
import { 
  Search, Plus, Upload, View, Delete, 
  TrendCharts, Wallet, DataAnalysis, Goods, Clock, EditPen,
  Monitor, MagicStick, InfoFilled, Refresh, Check, ArrowDown,
  CircleCheck, Download, QuestionFilled
} from '@element-plus/icons-vue'

interface PurchaseOrder {
  order_id: string
  item_count: number
  total_quantity: number
  total_amount: number
  purchase_date: string
  note?: string
  first_product_name: string
  items?: Array<{
    product_name: string
    current_price: number
    quantity: number
  }>
  est_profit_selling?: number
  est_profit_current?: number
  est_profit_predicted?: number
}

interface OrderDetailItem {
  id: number
  product_id: number
  product_name: string
  product_code: string
  purchase_price: number
  quantity: number
  subtotal: number
  predicted_price?: number
  predicted_profit?: number
  remaining_quantity: number
  current_stock: number
  current_price?: number
  selling_price?: number
}

interface OrderDetail {
  order_id: string
  status: string
  items: OrderDetailItem[]
  total_amount: number
  total_quantity: number
  item_count: number
  purchase_date: string
  note?: string
  est_profit_selling?: number
  est_profit_current?: number
  est_profit_predicted?: number
}

interface Product {
  id: number
  code: string
  name: string
  alias?: string
}

// 订单商品项
interface OrderItem {
  key: number
  product_id: number | undefined
  purchase_price: number | undefined
  quantity: number | undefined
  current_price?: number
  predicted_price?: number
  selling_price?: number
}

const loading = ref(false)
const isEditing = ref(false)
const activeTab = ref('completed') // completed, pending
const orders = ref<PurchaseOrder[]>([])
const total = ref(0)
const totalAmount = ref(0)
const products = ref<Product[]>([])
const importInput = ref<any>(null)
const orderHtmlInput = ref<any>(null)
const swapHtmlInput = ref<any>(null)

// 商品搜索过滤
const { filteredProducts, handleFilter, handleVisibleChange, getProductLabel } = useProductFilter(products)

// 查询参数
const queryParams = reactive({
  page: 1,
  page_size: 20,
  product_id: undefined as number | undefined,
  year: new Date().getFullYear()
})

// 年度统计数据
const annualStats = ref({
  total_cost: 0,
  sku_count: 0,
  total_qty: 0,
  est_profit: 0
})

// 网页采集助手
const webAssistantVisible = ref(false)
const platformUrl = 'https://www.jinye.cn/'
const capturing = ref(false)

const currentYear = new Date().getFullYear()
const years = computed(() => {
  const list = []
  for (let y = currentYear; y >= 2026; y--) {
    list.push(y)
  }
  return list
})

// 新增订单对话框
const dialogVisible = ref(false)
const submitting = ref(false)
const orderNote = ref('')
const orderItems = ref<OrderItem[]>([])
let itemKeyCounter = 0

// 订单详情对话框
const detailDialogVisible = ref(false)
const detailLoading = ref(false)
const detailSubmitting = ref(false)
const orderDetail = ref<OrderDetail | null>(null)
const detailSearchKeyword = ref('')
const debouncedSearchKeyword = ref('')
let searchDebounceTimer: any = null

// 监听搜索词变化并防抖
watch(detailSearchKeyword, (newVal) => {
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
  searchDebounceTimer = setTimeout(() => {
    debouncedSearchKeyword.value = newVal
  }, 300)
})

const orderLimit = ref<number | undefined>(undefined)
const selectedDetailRows = ref<any[]>([])

// 过滤后的详情列表
const filteredDetailItems = computed(() => {
  if (!orderDetail.value) return []
  const kw = debouncedSearchKeyword.value.trim().toLowerCase()
  if (!kw) return orderDetail.value.items
  return orderDetail.value.items.filter(i => 
    i.product_name.toLowerCase().includes(kw) || 
    i.product_code.toLowerCase().includes(kw)
  )
})

// 剩余限额
const remainingQuota = computed(() => {
  if (orderLimit.value === undefined) return null
  return orderLimit.value - detailTotalAmount.value
})

// 详情选中项 ID 集合
const selectedIdsSet = computed(() => {
  const set = new Set()
  selectedDetailRows.value.forEach(r => set.add(getRowKey(r)))
  return set
})

// 计算订单总金额
const orderTotalAmount = computed(() => {
  return orderItems.value.reduce((sum, item) => {
    if (item.purchase_price && item.quantity) {
      return sum + item.purchase_price * item.quantity
    }
    return sum
  }, 0)
})

// 计算当前总盈亏
const orderTotalCurrentProfit = computed(() => {
  return orderItems.value.reduce((sum, item) => {
    const cp = item.current_price ?? 0
    const bp = item.purchase_price ?? 0
    const qty = item.quantity ?? 0
    return sum + (cp - bp) * qty
  }, 0)
})

// 计算预测总盈亏
const orderTotalPredictedProfit = computed(() => {
  return orderItems.value.reduce((sum, item) => {
    const pp = item.predicted_price ?? 0
    const bp = item.purchase_price ?? 0
    const qty = item.quantity ?? 0
    return sum + (pp - bp) * qty
  }, 0)
})

// 计算订单总数量
const orderTotalQuantity = computed(() => {
  return orderItems.value.reduce((sum, item) => {
    return sum + (item.quantity || 0)
  }, 0)
})

// 订单详情实时总额
const detailTotalAmount = computed(() => {
  if (!orderDetail.value) return 0
  return orderDetail.value.items.reduce((s, i) => s + (i.purchase_price * i.quantity), 0)
})

const detailTotalQuantity = computed(() => {
  if (!orderDetail.value) return 0
  return orderDetail.value.items.reduce((s, i) => s + i.quantity, 0)
})

const detailTotalCurrentProfit = computed(() => {
  if (!orderDetail.value) return 0
  return orderDetail.value.items.reduce((sum, item) => {
    const cp = item.current_price ?? 0
    const bp = item.purchase_price ?? 0
    const qty = item.quantity ?? 0
    return sum + (cp - bp) * qty
  }, 0)
})

const detailTotalPredictedProfit = computed(() => {
  if (!orderDetail.value) return 0
  return orderDetail.value.items.reduce((sum, item) => {
    const pp = item.predicted_price ?? 0
    const bp = item.purchase_price ?? 0
    const qty = item.quantity ?? 0
    return sum + (pp - bp) * qty
  }, 0)
})

// Excel 导入预览
const importPreviewVisible = ref(false)
const importActiveTab = ref('existing')
const importResults = reactive({
  existing: [] as any[],
  missing: [] as any[],
  errors: [] as any[]
})

// 页面当前页行情总盈亏
const pageTotalCurrentProfit = computed(() => {
  return orders.value.reduce((sum, order) => sum + (order.est_profit_current || 0), 0)
})

// 页面当前页预测总盈亏
const pageTotalPredictedProfit = computed(() => {
  return orders.value.reduce((sum, order) => sum + (order.est_profit_predicted || 0), 0)
})

const planDialogVisible = ref(false)
const planContent = ref('')

async function handleGeneratePlan(order: any) {
  const items = order.items || []
  if (!items.length) {
    ElMessage.warning('订单内暂无商品，无法生成方案')
    return
  }
  
  const loading = ElLoading.service({ text: '正在根据实时行情生成辅助订货方案...', background: 'rgba(255,255,255,0.7)' })
  try {
    const lines = items.map((i: any) => `${i.product_name} x ${i.quantity}`)
    const tQty = order.total_quantity || items.reduce((s: number, i: any) => s + (i.quantity || 0), 0)
    
    planContent.value = `【订货方案摘要】\n单号: ${order.order_id}\n日期: ${formatDate(order.purchase_date)}\n----------------\n${lines.join('\n')}\n----------------\n合计总量: ${tQty} 件`
    planDialogVisible.value = true
  } finally {
    loading.close()
  }
}

async function copyPlan() {
  try {
    await navigator.clipboard.writeText(planContent.value)
    ElMessage.success('订货方案已复制到剪贴板')
  } catch (err) {
    ElMessage.error('复制失败，请手动选取文字复制')
  }
}

onMounted(() => {
  loadOrders()
  loadStats()
  loadProducts()
})

watch(() => storeStore.currentStoreId, () => {
  loadOrders()
  loadStats()
})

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
      status: activeTab.value,
      store_id: storeStore.currentStoreId
    }

    if (queryParams.year) {
      params.start_date = `${queryParams.year}-01-01 00:00:00`
      params.end_date = `${queryParams.year}-12-31 23:59:59`
    }

    const res: any = await purchaseApi.getOrders(params)
    orders.value = res.items || []
    total.value = res.total || 0
    totalAmount.value = res.total_amount || 0
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  try {
    const res: any = await purchaseApi.getStats({
      year: queryParams.year,
      status: activeTab.value,
      store_id: storeStore.currentStoreId
    })
    annualStats.value = res
  } catch (error) {
    console.error(error)
  }
}

async function handleConfirmOrder(orderId: string) {
  try {
    await ElMessageBox.confirm('确认这笔进货订单已入库？确认后将正式增加库存。', '确认入库', {
      confirmButtonText: '确认入库',
      cancelButtonText: '取消',
      type: 'success'
    })
    
    await purchaseApi.confirmOrder(orderId)
    ElMessage.success('订单已确认入库，库存已更新')
    loadOrders()
  } catch (error) {
    if (error !== 'cancel') {
      console.error(error)
    }
  }
}

async function handleCancelOrder(orderId: string) {
  try {
    await ElMessageBox.confirm('确定要取消并删除这笔待进货单吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await purchaseApi.cancelOrder(orderId)
    ElMessage.success('订单已取消')
    loadOrders()
  } catch (error) {
    if (error !== 'cancel') {
      console.error(error)
    }
  }
}

async function loadProducts() {
  try {
    const res: any = await productApi.getList({ page_size: 1000 })
    products.value = res.items || []
  } catch (error) {
    console.error(error)
  }
}

function handleSearch() {
  queryParams.page = 1
  loadOrders()
}

function handlePageChange(page: number) {
  queryParams.page = page
  loadOrders()
}

/**
 * 导出进货订单为 Excel
 */
async function exportOrder(order: any) {
  try {
    let orderData = order
    // 如果传入的是简略信息，先获取详情
    if (!order.items || order.items.length === 0) {
      const loadingInstance = ElLoading.service({ text: '正在准备导出数据...' })
      try {
        orderData = await purchaseApi.getOrderDetail(order.order_id)
      } finally {
        loadingInstance.close()
      }
    }

    const items = orderData.items || []
    const exportItems = items.map((item: any) => {
      const bp = item.purchase_price || 0
      const qty = item.quantity || 0
      const cp = item.current_price || 0
      const pp = item.predicted_price || 0
      
      return {
        '商品名称': item.product_name,
        '商品编号': item.product_code || '-',
        '进货单价': `¥${bp.toFixed(2)}`,
        '数量': qty,
        '小计': `¥${(bp * qty).toFixed(2)}`,
        '当前市价': `¥${cp.toFixed(2)}`,
        '预测价': `¥${pp.toFixed(2)}`,
        '行情盈亏': `¥${((cp - bp) * qty).toFixed(2)}`,
        '预测盈亏': `¥${((pp - bp) * qty).toFixed(2)}`
      }
    })

    // 添加统计行
    exportItems.push({
      '商品名称': '合计',
      '商品编号': '-',
      '进货单价': '-',
      '数量': orderData.total_quantity || orderData.items.reduce((s: number, i: any) => s + i.quantity, 0),
      '小计': `¥${(orderData.total_amount || 0).toFixed(2)}`,
      '当前市价': '-',
      '预测价': '-',
      '行情盈亏': `¥${(orderData.est_profit_selling || 0).toFixed(2)}`,
      '预测盈亏': `¥${(orderData.est_profit_predicted || 0).toFixed(2)}`
    })

    const ws = XLSX.utils.json_to_sheet(exportItems)
    const wb = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(wb, ws, '进货清单')
    XLSX.writeFile(wb, `进货订单_${order.order_id}.xlsx`)
    ElMessage.success('导出成功')
  } catch (error) {
    console.error(error)
    ElMessage.error('导出失败')
  }
}

// ========== 订单详情 ==========

async function viewOrderDetail(order: PurchaseOrder) {
  detailDialogVisible.value = true
  detailLoading.value = true
  orderDetail.value = null
  detailSearchKeyword.value = ''
  orderLimit.value = undefined
  selectedDetailRows.value = []
  
  try {
    const res: any = await purchaseApi.getOrderDetail(order.order_id)
    orderDetail.value = res
  } catch (error) {
    ElMessage.error('获取订单详情失败')
  } finally {
    detailLoading.value = false
  }
}

async function handleSaveDetail() {
  if (!orderDetail.value) return
  
  // 检查新添加的商品是否填写完整
  const invalidItem = orderDetail.value.items.find(i => !i.id && (!i.product_id || !i.purchase_price))
  if (invalidItem) {
    ElMessage.warning('请选择商品并填写进货单价')
    return
  }

  detailSubmitting.value = true
  try {
    await purchaseApi.updateOrder(orderDetail.value.order_id, {
      items: orderDetail.value.items.map(item => ({
        id: item.id,
        product_id: item.product_id,
        purchase_price: item.purchase_price,
        quantity: item.quantity
      })),
      note: orderDetail.value.note
    })
    ElMessage.success('订单修改已保存')
    detailDialogVisible.value = false
    loadOrders()
  } catch (error) {
    console.error(error)
  } finally {
    detailSubmitting.value = false
  }
}

function addDetailItem() {
  if (!orderDetail.value) return
  orderDetail.value.items.push({
    id: 0,
    temp_key: Date.now() + Math.random(), // 临时唯一 key
    product_id: undefined,
    product_name: '',
    product_code: '',
    purchase_price: 0,
    quantity: 1,
    subtotal: 0,
    current_stock: 0,
    current_price: 0,
    predicted_price: 0
  } as any)
}

async function handleDetailProductChange(row: any, productId: number) {
  const product = products.value.find(p => p.id === productId)
  if (product) {
    row.product_name = product.name
    row.product_code = product.code
    
    try {
      // 获取最后一次进货价
      const lastPrice: any = await purchaseApi.getLastPrice(productId)
      row.purchase_price = lastPrice || 0
      
      // 获取当前和预测价
      const prodDetail: any = await productApi.getById(productId, { store_id: storeStore.currentStoreId })
      row.current_price = prodDetail.current_price
      row.predicted_price = prodDetail.predicted_price
      row.selling_price = prodDetail.store_selling_price || prodDetail.selling_price
      
      row.subtotal = row.purchase_price * row.quantity
    } catch (error) {
      console.error(error)
    }
  }
}

// ========== 新增订单 ==========

function openAddDialog() {
  orderNote.value = ''
  orderItems.value = [createNewItem()]
  dialogVisible.value = true
}

function createNewItem(): OrderItem {
  return {
    key: ++itemKeyCounter,
    product_id: undefined,
    purchase_price: undefined,
    quantity: 0
  }
}

async function onProductSelect(productId: number, item: OrderItem) {
  if (!productId) {
    item.current_price = undefined
    item.predicted_price = undefined
    return
  }
  
  // 1. 获取上次进货价
  purchaseApi.getLastPrice(productId, { store_id: storeStore.currentStoreId }).then((res: any) => {
    if (res.price !== null) {
      item.purchase_price = res.price
    }
  }).catch(e => console.error('获取最近进货价失败:', e))

  // 2. 获取当前预测价格与售价
  priceApi.getPrediction(productId, { store_id: storeStore.currentStoreId }).then((res: any) => {
    item.current_price = res.current_price
    item.predicted_price = res.predicted_price
    // 从独立的商品详情中获取参考售价
    productApi.getById(productId, { store_id: storeStore.currentStoreId }).then((p: any) => {
      item.selling_price = p.store_selling_price || p.selling_price
    })
  }).catch(e => console.error('获取价格信息失败:', e))
}

function addOrderItem() {
  const newItem = createNewItem()
  orderItems.value = [...orderItems.value, newItem]
}

function removeOrderItem(index: number) {
  if (orderItems.value.length > 1) {
    orderItems.value.splice(index, 1)
  }
}

async function handleSubmit() {
  const validItems = orderItems.value.filter(
    item => item.product_id && item.purchase_price && item.quantity
  )
  
  if (validItems.length === 0) {
    ElMessage.warning('请至少添加一个有效的商品')
    return
  }
  
  const incompleteItems = orderItems.value.filter(
    item => (item.product_id || item.purchase_price || item.quantity) && 
            !(item.product_id && item.purchase_price && item.quantity)
  )
  
  if (incompleteItems.length > 0) {
    ElMessage.warning('请填写完整商品信息，或删除未完成的行')
    return
  }
  
  submitting.value = true
  try {
    const res: any = await purchaseApi.createBatch({
      items: validItems.map(item => ({
        product_id: item.product_id!,
        purchase_price: item.purchase_price!,
        quantity: item.quantity!
      })),
      status: activeTab.value === 'pending' ? 'pending' : 'completed',
      store_id: storeStore.currentStoreId,
      note: orderNote.value || undefined
    })
    
    ElMessage.success(res.message || `成功创建 ${res.success_count} 条进货记录`)
    dialogVisible.value = false
    // 重置表单
    orderItems.value = [createNewItem()]
    orderNote.value = ''
    loadOrders()
  } catch (error) {
    // 错误已处理
  } finally {
    submitting.value = false
  }
}

async function handleImport(event: any) {
  const file = event.target.files[0]
  if (!file) return

  const loadingInstance = ElLoading.service({ text: '正在解析进货文件...' })
  try {
    const res: any = await purchaseApi.parseFile(file)
    showImportPreview(res, 'Excel')
  } catch (error) {
    console.error(error)
  } finally {
    loadingInstance.close()
    event.target.value = ''
  }
}

async function handleOrderHtmlImport(event: any) {
  const file = event.target.files[0]
  if (!file) return

  const loadingInstance = ElLoading.service({ text: '正在解析订货平台网页...' })
  try {
    const res: any = await purchaseApi.parseOrderHtml(file)
    showImportPreview(res, '网页定单')
  } catch (error) {
    console.error(error)
  } finally {
    loadingInstance.close()
    event.target.value = ''
  }
}

/**
 * 平台网页采集逻辑
 * 提示：由于浏览器同源策略限制，直接从父窗口读取 iframe 内容在非同域下受限。
 * 这里我们提供一个便捷的“代码捕获”方案。
 */
async function handleCaptureOrder() {
  capturing.value = true
  try {
    // 弹窗提示用户执行简单的控制台命令或使用辅助捕捉
    await ElMessageBox.confirm(
      '【智能捕捉步骤】\n1. 在下方网页中进入订货定单页\n2. 按 F12 打开控制台 (Console)\n3. 粘贴并回车运行我们为您准备的提取指令\n4. 回到本页面点击“完成捕捉”',
      '提取数据引导',
      {
        confirmButtonText: '复制提取指令并继续',
        cancelButtonText: '取消',
        type: 'info'
      }
    )
    
    // 复制指令到剪贴板
    const script = `copy(document.documentElement.outerHTML); alert('网页内容已复制到剪贴板，请回到系统粘贴！');`
    await navigator.clipboard.writeText(script)
    ElMessage.success('提取指令已复制，请在 F12 控制台中运行')
    
    // 弹出输入框接收 HTML
    const result = await ElMessageBox.prompt('请将控制台复制出的 HTML 内容（或直接 Ctrl+V）粘贴在此处', '完成数据同步', {
      confirmButtonText: '开始解析',
      cancelButtonText: '取消',
      inputType: 'textarea',
      inputPlaceholder: '粘贴 HTML 内容...'
    }) as any
    
    const html = result.value
    
    if (html) {
      const loadingInstance = ElLoading.service({ text: '智能识别采集数据...' })
      try {
        const res: any = await purchaseApi.parseOrderText({ html })
        showImportPreview(res, '平台采集', true) // 使用追加模式
      } finally {
        loadingInstance.close()
      }
    }
  } catch (err) {
    if (err !== 'cancel') console.error(err)
  } finally {
    capturing.value = false
  }
}

async function handleSwapHtmlImport(event: any) {
  const file = event.target.files[0]
  if (!file) return

  const loadingInstance = ElLoading.service({ text: '正在解析互换申请页...' })
  try {
    const res: any = await purchaseApi.parseSwapHtml(file)
    showImportPreview(res, '互换申请')
  } catch (error) {
    console.error(error)
  } finally {
    loadingInstance.close()
    event.target.value = ''
  }
}

// 计算条目总盈亏的核心辅助（处理 -0.00 和数值类型）
function calcProfit(priceA: any, priceB: any, qty: any): number {
  const diff = Number(priceA || 0) - Number(priceB || 0)
  const total = diff * Number(qty || 0)
  // 核心修复：JS 中 -0.001 * 0 仍可能表现为 -0，在此强制正向化
  return Math.abs(total) < 0.0001 ? 0 : total
}

function showImportPreview(res: any, source: string, append: boolean = false) {
  const newExisting = (res.existing || []).map((item: any) => ({
    ...item,
    // orderable_qty 是可订量，quantity 是可用量（配额），order_quantity 用于用户编辑
    order_quantity: item.order_quantity || item.orderable_qty || item.quantity || 0 
  }))
  const newMissing = res.missing || []
  const newErrors = res.errors || []
  
  if (append) {
    // 追加逻辑：检查重复项
    const existingIds = new Set(importResults.existing.map((i: any) => i.product_id || i.raw_name))
    newExisting.forEach((i: any) => {
      const key = i.product_id || i.raw_name
      if (!existingIds.has(key)) {
        importResults.existing.push(i)
      } else {
        // 如果已存在，更新数量
        const idx = importResults.existing.findIndex((ex: any) => (ex.product_id || ex.raw_name) === key)
        if (idx !== -1) importResults.existing[idx].order_quantity = i.order_quantity
      }
    })
    
    // Missing 也追加
    const missingNames = new Set(importResults.missing.map((i: any) => i.raw_name))
    newMissing.forEach((i: any) => {
      if (!missingNames.has(i.raw_name)) {
        importResults.missing.push(i)
      }
    })
    
    importResults.errors = [...(importResults.errors || []), ...newErrors]
  } else {
    // 覆盖逻辑 — 同样执行去重（按 product_id 或 raw_name）
    const seenKeys = new Set()
    const dedupedExisting: any[] = []
    newExisting.forEach((i: any) => {
      const key = i.product_id || i.raw_name
      if (!seenKeys.has(key)) {
        seenKeys.add(key)
        dedupedExisting.push(i)
      }
    })
    
    const seenMissingNames = new Set()
    const dedupedMissing: any[] = []
    newMissing.forEach((i: any) => {
      if (!seenMissingNames.has(i.raw_name)) {
        seenMissingNames.add(i.raw_name)
        dedupedMissing.push(i)
      }
    })
    
    importResults.existing = dedupedExisting
    importResults.missing = dedupedMissing
    importResults.errors = newErrors
  }
  
  if (importResults.existing.length > 0 || importResults.missing.length > 0) {
    importPreviewVisible.value = true
    importActiveTab.value = importResults.existing.length > 0 ? 'existing' : 'missing'
    // 显示调试信息帮助定位解析问题
    const debugInfo = res.debug_info ? ` [HTML解析: ${res.debug_info.parsed_from_html}条]` : ''
    ElMessage.success(`从${source}解析出 ${newExisting.length + newMissing.length} 条数据${debugInfo}`)
  } else {
    const errorDetail = res.errors?.join('\n') || '未发现有效进货数据'
    ElMessageBox.alert(errorDetail, '导入解析失败', { 
      confirmButtonText: '确定',
      type: 'error' 
    })
  }
}

function clearImportResults() {
  importResults.existing = []
  importResults.missing = []
  importResults.errors = []
  importPreviewVisible.value = false
}

// 计算当前总盈亏
const totalCurrentProfit = computed(() => {
  return importResults.existing.reduce((sum, item) => {
    return sum + calcProfit(item.current_price, item.purchase_price, item.order_quantity)
  }, 0)
})

// 计算预测总盈亏
const totalPredictedProfit = computed(() => {
  return importResults.existing.reduce((sum, item) => {
    return sum + calcProfit(item.predicted_price, item.purchase_price, item.order_quantity)
  }, 0)
})

/**
 * 手动匹配：将未识别的商品行关联到系统商品
 */
function confirmManualMatch(productId: number, row: any, index: number) {
  const product = products.value.find(p => p.id === productId)
  if (!product) return

  const matchedItem = {
    ...row,
    product_id: product.id,
    product_name: product.name,
    product_code: product.code
  }

  importResults.missing.splice(index, 1)
  importResults.existing.push(matchedItem)
  importResults.existing.sort((a, b) => a.row - b.row)
  
  ElMessage.success(`已手动匹配商品：${product.name}`)
}

/**
 * 助手函数：判断盈亏样式
 */
function getProfitClass(val: any, base: any = 0): string {
  const diff = Number(val || 0) - Number(base || 0)
  if (Math.abs(diff) < 0.001) return 'neutral'
  return diff > 0 ? 'up' : 'down'
}

/**
 * 判断商品是否亏损（当前价低于批发价）
 */
function isLossItem(row: any): boolean {
  if (row.current_price == null) return false
  return Number(row.current_price) < Number(row.purchase_price)
}

/**
 * 查找盈亏替代商品建议
 * 优化逻辑：先搜 ±20%，不足 10 条再搜 ±50%，以此类推
 */
function getSimilarProfitableItems(row: any) {
  const basePrice = Number(row.purchase_price || 0)
  if (basePrice <= 0) return { items: [], hasNear: false }
  
  // 全部可盈利的对比项
  const pool = importResults.existing
    .filter((item: any) => {
      if (item.product_id === row.product_id) return false
      if (item.current_price == null) return false
      return Number(item.current_price) > Number(item.purchase_price || 0)
    })
    .map((item: any) => ({
      ...item,
      unit_profit: Number(item.current_price) - Number(item.purchase_price),
      diff_pct: Math.abs(Number(item.purchase_price) - basePrice) / basePrice
    }))
    .sort((a: any, b: any) => b.unit_profit - a.unit_profit)

  // 1. 同级搜索 ±20%
  const nearItems = pool.filter(i => i.diff_pct <= 0.2).map(i => ({...i, range: '核心价位'}))
  if (nearItems.length >= 8) {
    return { items: nearItems.slice(0, 10), hasNear: true }
  }

  // 2. 扩搜 ±50%
  const mediumItems = pool.filter(i => i.diff_pct > 0.2 && i.diff_pct <= 0.5).map(i => ({...i, range: '近似价位'}))
  const merged = [...nearItems, ...mediumItems]
  if (merged.length >= 6) {
    return { items: merged.slice(0, 10), hasNear: nearItems.length > 0 }
  }

  // 3. 全局扩搜
  const farItems = pool.filter(i => i.diff_pct > 0.5).map(i => ({...i, range: '其他价位'}))
  const finalMerged = [...merged, ...farItems]
  return { items: finalMerged.slice(0, 10), hasNear: nearItems.length > 0 }
}

/**
 * 详情行唯一标识
 */
function getRowKey(row: any) {
  // 使用 stable key 保证渲染性能
  return row.id || row.product_id || row.product_name || `new_${row.temp_key || 0}`
}

/**
 * 详情行样式
 */
function detailRowClassName({ row }: { row: any }) {
  if (selectedIdsSet.value.has(getRowKey(row))) {
    return 'selected-row';
  }
  return '';
}

async function startBatchImport() {
  if (importResults.existing.length === 0) {
    ElMessage.warning('没有可导入的商品')
    return
  }

  const newItems = importResults.existing.map((item: any) => ({
    product_id: item.product_id,
    purchase_price: item.purchase_price,
    quantity: item.order_quantity ?? 0
  }))

  const loadingInstance = ElLoading.service({ text: '正在创建待进货单...' })
  try {
    await purchaseApi.createBatch({
      items: newItems,
      status: 'pending',
      store_id: storeStore.currentStoreId,
      note: `辅助订货转入 - ${new Date().toLocaleDateString()}`
    })
    ElMessage.success('已成功保存为待进货单')
    importPreviewVisible.value = false
    activeTab.value = 'pending'
    loadOrders()
  } catch (error) {
    console.error(error)
  } finally {
    loadingInstance.close()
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
 * 显示首个商品名称 + 其他数量
 */
function getOrderSummary(order: PurchaseOrder): string {
  if (order.item_count === 1) {
    return order.first_product_name
  }
  return `${order.first_product_name} 等 ${order.item_count} 种商品`
}

function getTrendClass(item: OrderItem) {
  if (!item.current_price || !item.predicted_price) return ''
  if (item.predicted_price > item.current_price) return 'trend-up'
  if (item.predicted_price < item.current_price) return 'trend-down'
  return 'trend-stable'
}
</script>

<template>
  <div class="purchases-page">
    <div class="page-title-section">
      <div class="title-content">
        <h1>进货管理</h1>
        <p>采购计划录入、库存入库确认及年度收益预估</p>
      </div>
      <div class="title-actions">
        <el-button type="primary" size="large" @click="openAddDialog" class="premium-add-btn">
          <el-icon><Plus /></el-icon> {{ activeTab === 'pending' ? '创建计划单' : '进货录入' }}
        </el-button>
      </div>
    </div>

    <div class="tabs-container-premium">
      <el-tabs v-model="activeTab" class="custom-tabs" @tab-change="loadOrders">
        <el-tab-pane label="进货历史 (已入库)" name="completed" />
        <el-tab-pane label="待进货单 (计划中)" name="pending" />
      </el-tabs>
    </div>
    
    <!-- 统计看板 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card-premium spending">
          <div class="stat-icon-wrapper">
            <el-icon><Wallet /></el-icon>
          </div>
          <div class="stat-main">
            <div class="stat-label-row">{{ activeTab === 'completed' ? '已购总额' : '预估采购总额' }}</div>
            <div class="stat-value-row">
              <span class="value">¥{{ annualStats.total_cost.toLocaleString() }}</span>
              <span class="sub-value">{{ annualStats.total_qty.toLocaleString() }} 件</span>
            </div>
          </div>
        </div>
      </el-col>
      
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card-premium profit">
          <div class="stat-icon-wrapper">
            <el-icon><PriceTag /></el-icon>
          </div>
          <div class="stat-main">
            <div class="stat-label-row">本页行情总盈亏</div>
            <div class="stat-value-row">
              <span :class="['value', pageTotalCurrentProfit >= 0 ? 'up' : 'down']">¥{{ pageTotalCurrentProfit.toLocaleString(undefined, {maximumFractionDigits:0}) }}</span>
              <span class="sub-value">实时行情基准</span>
            </div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card-premium predict">
          <div class="stat-icon-wrapper">
            <el-icon><DataAnalysis /></el-icon>
          </div>
          <div class="stat-main">
            <div class="stat-label-row">本页预测总盈亏</div>
            <div class="stat-value-row">
              <span :class="['value', pageTotalPredictedProfit >= 0 ? 'up' : 'down']">¥{{ pageTotalPredictedProfit.toLocaleString(undefined, {maximumFractionDigits:0}) }}</span>
              <span class="sub-value">AI 趋势基准</span>
            </div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card-premium orders">
          <div class="stat-icon-wrapper">
            <el-icon><Goods /></el-icon>
          </div>
          <div class="stat-main">
            <div class="stat-label-row">商品品种 / 总单数</div>
            <div class="stat-value-row">
              <span class="value">{{ annualStats.sku_count }}</span>
              <span class="sub-value">{{ total || 0 }} 笔订单</span>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>
    
    <!-- 搜索与操作综合栏 -->
    <div class="action-search-bar-refined">
      <div class="search-left">
        <el-form :inline="true" @submit.prevent="handleSearch" class="compact-form">
          <el-form-item label="对应年份">
            <el-select v-model="queryParams.year" style="width: 130px">
              <el-option v-for="y in years" :key="y" :label="`${y}年度`" :value="y" />
            </el-select>
          </el-form-item>
          <el-form-item label="商品名称">
            <el-select
              v-model="queryParams.product_id"
              placeholder="搜索商品..."
              filterable
              :filter-method="handleFilter"
              clearable
              style="width: 240px"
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
            <el-button type="primary" :icon="Search" @click="handleSearch">检索单据</el-button>
          </el-form-item>
        </el-form>
      </div>

      <div class="action-right">
        <el-dropdown trigger="click">
          <el-button class="glass-btn">
            <el-icon><Upload /></el-icon> 数据同步 <el-icon class="el-icon--right"><arrow-down /></el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="importInput.click()">Excel 批量导入</el-dropdown-item>
              <el-dropdown-item @click="orderHtmlInput.click()">订货平台 HTML 导入</el-dropdown-item>
              <el-dropdown-item @click="swapHtmlInput.click()">互换辅助 HTML 导入</el-dropdown-item>
              <el-dropdown-item divided @click="webAssistantVisible = true">内嵌辅助采集助手</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <input type="file" ref="importInput" style="display: none" accept=".xlsx,.xls,.csv" @change="handleImport">
        <input type="file" ref="orderHtmlInput" style="display: none" accept=".html,.htm" @change="handleOrderHtmlImport">
        <input type="file" ref="swapHtmlInput" style="display: none" accept=".html,.htm" @change="handleSwapHtmlImport">
      </div>
    </div>
    
    <!-- 订单列表 -->
    <div class="rich-list-container" v-loading="loading">
      <div v-for="order in orders" :key="order.order_id" class="purchase-order-card">
        <div :class="['accent-strip', activeTab === 'completed' ? 'success' : 'primary']"></div>
        <div class="card-body">
          <div class="order-info-main">
            <div class="order-top">
              <h3 class="order-title">{{ getOrderSummary(order) }}</h3>
              <div class="status-badges">
                <el-tag :type="activeTab === 'completed' ? 'success' : 'warning'" size="small" effect="light" round>
                  {{ activeTab === 'completed' ? '已入库' : '待处理' }}
                </el-tag>
                <el-tag 
                  v-if="activeTab === 'completed' && order.total_amount > 0" 
                  type="info"
                  size="small" 
                  effect="plain"
                  round
                >
                  <el-icon><TrendCharts /></el-icon> ROI: {{ order.total_amount > 0 ? (((order.est_profit_selling || 0) / order.total_amount) * 100).toFixed(1) : '0.0' }}%
                </el-tag>
              </div>
            </div>

            <div class="order-meta-info">
              <div class="meta-box">
                <el-icon><Clock /></el-icon>
                <span>{{ formatDate(order.purchase_date) }}</span>
              </div>
              <div class="meta-box">
                <el-icon><Monitor /></el-icon>
                <code class="order-id">#{{ order.order_id }}</code>
              </div>
              <div v-if="order.note" class="meta-box">
                <el-icon><EditPen /></el-icon>
                <span class="note-text">{{ order.note }}</span>
              </div>
            </div>

            <div class="item-preview-pills" v-if="order.items && order.items.length">
              <span v-for="(item, idx) in order.items.slice(0, 4)" :key="idx" class="pill">
                {{ item.product_name }} <small>x{{ item.quantity }}</small>
              </span>
              <span v-if="order.item_count > 4" class="pill-more">+{{ order.item_count - 4 }}</span>
            </div>
          </div>

          <div class="order-stats-compact">
            <div class="compact-stat">
              <span class="label">采购总数量</span>
              <span class="value">{{ order.total_quantity || 0 }}</span>
            </div>

            <div class="compact-stat">
              <span class="label">进货总额</span>
              <span class="value">¥{{ order.total_amount.toLocaleString() }}</span>
            </div>
            
            <div class="compact-stat">
              <span class="label">行情总盈亏</span>
              <span :class="['value', (order.est_profit_current || 0) >= 0 ? 'profit-plus' : 'profit-minus']">
                {{ (order.est_profit_current || 0) >= 0 ? '+' : '' }}¥{{ (order.est_profit_current || 0).toFixed(0).toLocaleString() }}
              </span>
            </div>

            <div class="compact-stat highlight-stat">
              <span class="label">预测总盈亏</span>
              <span :class="['value', (order.est_profit_predicted || 0) >= 0 ? 'profit-plus' : 'profit-minus']">
                {{ (order.est_profit_predicted || 0) >= 0 ? '+' : '' }}¥{{ (order.est_profit_predicted || 0).toFixed(0).toLocaleString() }}
              </span>
            </div>
          </div>

          <div class="item-actions">
            <el-button type="primary" plain round @click="viewOrderDetail(order)">
              <el-icon><View /></el-icon> 查看详情
            </el-button>
            <div class="more-actions" v-if="activeTab === 'pending'">
              <el-button type="success" plain round @click="handleConfirmOrder(order.order_id)">
                <el-icon><Check /></el-icon> 确认入库
              </el-button>
              <el-button type="info" plain round @click="handleGeneratePlan(order)">
                <el-icon><Monitor /></el-icon> 生成订货方案
              </el-button>
              <el-button type="danger" plain round @click="handleCancelOrder(order.order_id)">
                <el-icon><Delete /></el-icon> 删除
              </el-button>
            </div>
            <div class="more-actions" v-else>
              <el-button type="info" plain round @click="exportOrder(order)">
                <el-icon><Download /></el-icon> 导出清单
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <el-empty v-if="orders.length === 0" description="暂无进货数据记录" />
    </div>

    <el-pagination
      v-model:current-page="queryParams.page"
      :page-size="queryParams.page_size"
      :total="total"
      layout="total, prev, pager, next"
      @current-change="handlePageChange"
      style="margin-top: 32px; justify-content: center;"
    />
    
    <!-- 订单详情对话框 -->
    <el-dialog 
      v-model="detailDialogVisible" 
      :title="`进货订单详情`" 
      width="1100px"
      class="detail-dialog"
      append-to-body
      destroy-on-close
    >
      <div v-loading="detailLoading" style="min-height: 480px">
        <template v-if="orderDetail">
          <!-- 订单玻璃拟态元数据栏 -->
          <!-- 订单玻璃拟态元数据栏 -->
          <div class="order-metadata-glass">
            <div class="meta-item">
              <span class="label">订单编号</span>
              <span class="value copyable">#{{ orderDetail.order_id }}</span>
            </div>
            <div class="meta-item">
              <span class="label">当前状态状态</span>
              <div class="status-badge" :class="orderDetail.status">
                <el-icon><component :is="orderDetail.status === 'pending' ? 'Refresh' : 'CircleCheck'" /></el-icon>
                {{ orderDetail.status === 'completed' ? '已入库' : '待处理' }}
              </div>
            </div>
            <div class="meta-item">
              <span class="label">负责人 / 门店</span>
              <span class="value">{{ storeStore.currentStore?.name || '全局默认' }}</span>
            </div>
            <div class="meta-item">
              <span class="label">单据日期</span>
              <span class="value theme-text">{{ orderDetail.purchase_date ? formatDate(orderDetail.purchase_date) : '-' }}</span>
            </div>
            <div class="meta-item limit-setter">
              <span class="label">本次订货限额</span>
              <el-input-number 
                v-model="orderLimit" 
                placeholder="设置限额" 
                size="small" 
                :controls="false"
                :min="0"
                style="width: 100px"
              />
            </div>
          </div>

          <!-- 进货详情统计看板 -->
          <!-- 进货详情统计面板 -->
          <el-row :gutter="16" class="detail-stats-grid">
            <el-col :span="5">
              <div class="glass-stat-card">
                <div class="icon-box blue"><Wallet /></div>
                <div class="stat-info">
                  <div class="label">进货总成本</div>
                  <div class="value">{{ formatCurrency(detailTotalAmount) }}</div>
                </div>
              </div>
            </el-col>
            <el-col :span="5">
              <div class="glass-stat-card" :class="(remainingQuota !== null && remainingQuota < 0) ? 'quota-error' : 'quota-safe'">
                <div class="icon-box"><Wallet /></div>
                <div class="stat-info">
                  <div class="label">剩余限额度</div>
                  <div class="value">{{ remainingQuota === null ? '-' : formatCurrency(remainingQuota) }}</div>
                </div>
              </div>
            </el-col>
            <el-col :span="5">
              <div class="glass-stat-card highlight" :class="detailTotalCurrentProfit >= 0 ? 'up' : 'down'">
                <div class="icon-box"><TrendCharts /></div>
                <div class="stat-info">
                  <div class="label">行情总盈亏</div>
                  <div class="value">{{ formatCurrency(detailTotalCurrentProfit) }}</div>
                </div>
              </div>
            </el-col>
            <el-col :span="5">
              <div class="glass-stat-card highlight" :class="detailTotalPredictedProfit >= 0 ? 'up' : 'down'">
                <div class="icon-box"><MagicStick /></div>
                <div class="stat-info">
                  <div class="label">预测总盈亏</div>
                  <div class="value">{{ formatCurrency(detailTotalPredictedProfit) }}</div>
                </div>
              </div>
            </el-col>
            <el-col :span="4">
              <div class="glass-stat-card">
                <div class="icon-box warning"><Goods /></div>
                <div class="stat-info">
                  <div class="label">采购数量</div>
                  <div class="value">{{ detailTotalQuantity }} <small>件</small></div>
                </div>
              </div>
            </el-col>
          </el-row>
          
          <div class="premium-note-box">
             <el-icon><EditPen /></el-icon>
             <div class="note-content">
               <span class="note-label">业务备注：</span>
               <el-input 
                 v-if="orderDetail.status === 'pending'"
                 v-model="orderDetail.note" 
                 placeholder="录入业务备注信息..." 
                 size="small"
                 class="embedded-note-input"
               />
               <span v-else class="note-text">{{ orderDetail.note || '无业务备注内容' }}</span>
             </div>
          </div>
          
          <div class="section-title-with-extra">
            <div class="left-parts">
               <span class="title">采购商品明细清单</span>
               <el-tag effect="plain" type="info" size="small" round>{{ orderDetail.items.length }} 种商品</el-tag>
               <el-input 
                 v-model="detailSearchKeyword" 
                 placeholder="按名称/编码快速检索..." 
                 size="small" 
                 prefix-icon="Search"
                 clearable
                 style="width: 200px; margin-left: 16px"
               />
            </div>
            
            <div class="action-parts">
              <el-button 
                v-if="orderDetail.status === 'pending'" 
                type="primary" 
                link
                class="add-item-btn"
                @click="addDetailItem"
              >
                <el-icon><Plus /></el-icon> 增补明细条目
              </el-button>
            </div>
          </div>

          <el-table 
            :data="filteredDetailItems" 
            border 
            class="detail-table premium-table"
            header-cell-class-name="table-header-cell"
            :row-key="getRowKey"
            :row-class-name="detailRowClassName"
            @selection-change="(val: any[]) => selectedDetailRows = val"
          >
            <el-table-column 
              v-if="orderDetail.status === 'pending'" 
              type="selection" 
              width="50" 
              align="center" 
              :reserve-selection="true"
            />
            <el-table-column type="index" label="#" width="50" align="center" />
            <el-table-column label="商品基本信息" min-width="240">
              <template #default="{ row }">
                <div v-if="!row.id && orderDetail.status === 'pending'" class="edit-product">
                   <el-select
                    v-model="row.product_id"
                    placeholder="请选择商品"
                    filterable
                    size="default"
                    style="width: 100%"
                    @change="(val: number) => handleDetailProductChange(row, val)"
                  >
                    <el-option
                      v-for="p in products"
                      :key="p.id"
                      :label="getProductLabel(p)"
                      :value="p.id"
                    />
                  </el-select>
                </div>
                <div v-else class="product-cell-info">
                  <div class="name">{{ row.product_name }}</div>
                  <div class="code">{{ row.product_code }}</div>
                </div>
              </template>
            </el-table-column>
            
            <el-table-column label="价格体系 (进价/参考)" width="200" align="right">
              <template #default="{ row }">
                <div class="price-stack">
                  <div class="price-item">
                    <span class="price-label">本次实进:</span>
                    <div v-if="orderDetail.status === 'pending'" style="width: 80px">
                       <el-input-number 
                        v-model="row.purchase_price" 
                        :precision="2" :controls="false" size="small"
                        @change="() => row.subtotal = row.purchase_price * row.quantity"
                      />
                    </div>
                    <span v-else class="price-val main">¥{{ row.purchase_price.toLocaleString() }}</span>
                  </div>
                  <div class="price-item refs">
                    <span class="price-label">市价/预测:</span>
                    <div class="price-val-row">
                       <span class="ref-val">¥{{ (row.current_price || 0).toLocaleString() }}</span>
                       <span class="sep">/</span>
                       <span :class="['ref-val bold', getTrendClass(row as any)]">¥{{ (row.predicted_price || 0).toLocaleString() }}</span>
                    </div>
                  </div>
                </div>
              </template>
            </el-table-column>

            <el-table-column prop="quantity" label="采购数量" width="110" align="center">
              <template #default="{ row }">
                <div v-if="orderDetail && orderDetail.status === 'pending'">
                   <el-input-number 
                    v-model="row.quantity" 
                    :min="0" :precision="0" size="small"
                    style="width: 80px"
                    :controls="false"
                    @change="() => row.subtotal = row.purchase_price * row.quantity"
                  />
                </div>
                <span v-else class="qty-val">{{ row.quantity }}</span>
                <div class="text-gray xsmall">库存: {{ row.current_stock }}</div>
              </template>
            </el-table-column>

            <el-table-column label="盈亏分析 (行情 | 预测)" width="180" align="right">
              <template #default="{ row }">
                <div class="profit-compare-cell">
                  <div class="profit-line current" :class="(row.current_price - row.purchase_price) >= 0 ? 'up-text' : 'down-text'">
                    <span class="tag">行情:</span>
                    <span class="val">{{ (row.current_price - row.purchase_price) >= 0 ? '+' : '' }}{{ ((row.current_price - row.purchase_price) * row.quantity).toLocaleString(undefined, {maximumFractionDigits:0}) }}</span>
                  </div>
                  <div class="profit-line predicted" :class="(row.predicted_price - row.purchase_price) >= 0 ? 'up-text' : 'down-text'">
                    <span class="tag">预测:</span>
                    <span class="val">{{ (row.predicted_price - row.purchase_price) >= 0 ? '+' : '' }}{{ ((row.predicted_price - row.purchase_price) * row.quantity).toLocaleString(undefined, {maximumFractionDigits:0}) }}</span>
                  </div>
                </div>
              </template>
            </el-table-column>

            <el-table-column label="单项小计" width="110" align="right">
              <template #default="{ row }">
                <span class="subtotal-display">¥{{ (row.purchase_price * row.quantity).toLocaleString() }}</span>
              </template>
            </el-table-column>

            <el-table-column v-if="orderDetail && orderDetail.status === 'pending'" label="操作" width="80" align="center">
              <template #default="{ $index }">
                <el-button type="danger" link @click="() => orderDetail!.items.splice($index, 1)" :disabled="orderDetail!.items.length <= 1">
                  <el-icon><Delete /></el-icon> 
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </template>
        
        <el-empty v-else-if="!detailLoading" description="暂无进货单详情信息" />
      </div>
      
      <template #footer>
        <div class="dialog-footer-actions">
          <div class="left">
            <el-button v-if="orderDetail?.status === 'pending'" type="info" plain @click="handleGeneratePlan(orderDetail)">
              <el-icon><Monitor /></el-icon> 生成当前订货方案
            </el-button>
            <el-button v-if="orderDetail?.status === 'pending'" type="success" @click="handleConfirmOrder(orderDetail.order_id)">
              <el-icon><CircleCheck /></el-icon> 确认正式入库
            </el-button>
            <el-button v-if="orderDetail?.status === 'pending'" type="primary" :loading="detailSubmitting" @click="handleSaveDetail">
              保存当前修改
            </el-button>
            <el-button v-if="orderDetail?.status === 'pending'" type="danger" plain @click="handleCancelOrder(orderDetail.order_id)">
              <el-icon><Delete /></el-icon> 删除此计划
            </el-button>
            <el-button v-if="orderDetail?.status === 'completed'" type="info" plain @click="exportOrder(orderDetail)">
              <el-icon><Download /></el-icon> 导出进货清单
            </el-button>
          </div>
          <el-button @click="detailDialogVisible = false">关闭详情</el-button>
        </div>
      </template>
    </el-dialog>
    
    <!-- 新增订单对话框 -->
    <el-dialog 
      v-model="dialogVisible" 
      :title="isEditing ? '修改进货计划' : '进货单录入'" 
      width="1050px"
      class="order-form-dialog"
      :close-on-click-modal="false"
      append-to-body
      destroy-on-close
    >
      <div class="order-form">
        <div class="form-header-premium">
          <el-form-item label="订单备注">
            <el-input 
              v-model="orderNote" 
              placeholder="添加订单备注，如：XX批次、促销入库等" 
              style="width: 480px"
              :prefix-icon="EditPen"
            />
          </el-form-item>
        </div>
        
        <div class="section-title-with-extra">
          <span class="title">进货商品明细清单</span>
          <el-button type="primary" size="small" @click="addOrderItem" class="add-item-btn">
            <el-icon><Plus /></el-icon> 增行商品
          </el-button>
        </div>
        
        <el-table 
          :data="orderItems" 
          border 
          class="detail-table order-entry-table"
          header-cell-class-name="table-header-cell"
          max-height="480"
        >
          <el-table-column type="index" label="#" width="50" align="center" />
          <el-table-column label="商品选择" min-width="260">
            <template #default="{ row }">
              <el-select 
                v-model="row.product_id" 
                filterable
                :filter-method="handleFilter"
                placeholder="搜索名称 / 编号"
                style="width: 100%"
                @visible-change="handleVisibleChange"
                @change="(val: number) => onProductSelect(val, row)"
              >
                <el-option
                  v-for="p in filteredProducts"
                  :key="p.id"
                  :label="getProductLabel(p)"
                  :value="p.id"
                />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="进货单价 | 参考行情" width="220">
            <template #default="{ row }">
              <div class="price-entry-group">
                <el-input-number 
                  v-model="row.purchase_price" 
                  :min="0" :precision="2" :controls="false"
                  placeholder="本次实进价"
                  class="premium-input-number"
                  @change="() => row.subtotal = (row.purchase_price || 0) * (row.quantity || 0)"
                />
                <div class="reference-info-mini" v-if="row.product_id">
                  <div class="ref-row">
                    <span class="l blue">当前售: ¥{{ row.current_price?.toLocaleString() || '-' }}</span>
                    <span class="v">|</span>
                    <span :class="['l', getTrendClass(row)]">波动预: ¥{{ row.predicted_price?.toLocaleString() || '-' }}</span>
                  </div>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="110" align="center">
            <template #default="{ row }">
              <el-input-number 
                v-model="row.quantity" 
                :min="0" :precision="0" :controls="false"
                class="premium-input-number"
                @change="() => row.subtotal = (row.purchase_price || 0) * (row.quantity || 0)"
              />
            </template>
          </el-table-column>
          <el-table-column label="预期单项盈亏" width="160" align="right">
            <template #default="{ row }">
              <div class="profit-calc-stack" v-if="row.purchase_price && row.quantity">
                <div class="p-line current" :class="(row.current_price - row.purchase_price) >= 0 ? 'up-text' : 'down-text'">
                  {{ (row.current_price - row.purchase_price) >= 0 ? '+' : '' }}{{ ((row.current_price - row.purchase_price) * row.quantity).toLocaleString(undefined, {maximumFractionDigits:0}) }}
                </div>
                <div class="p-line predict" :class="(row.predicted_price - row.purchase_price) >= 0 ? 'up-text' : 'down-text'">
                  {{ (row.predicted_price - row.purchase_price) >= 0 ? '+' : '' }}{{ ((row.predicted_price - row.purchase_price) * row.quantity).toLocaleString(undefined, {maximumFractionDigits:0}) }}
                </div>
              </div>
              <span v-else class="text-placeholder">-</span>
            </template>
          </el-table-column>
          <el-table-column label="小计金额" width="120" align="right">
            <template #default="{ row }">
              <span class="subtotal-display">¥{{ ((row.purchase_price || 0) * (row.quantity || 0)).toLocaleString() }}</span>
            </template>
          </el-table-column>
          <el-table-column label="" width="60" align="center">
            <template #default="{ $index }">
              <el-button type="danger" link @click="removeOrderItem($index)" :disabled="orderItems.length <= 1">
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
              <span class="label">采购总量</span>
              <span class="value">{{ orderTotalQuantity }} <small>件</small></span>
            </div>
          </div>
          <div class="summary-block finance">
            <div class="summary-item">
              <span class="label">合计预估应付</span>
              <span class="value main-price">{{ formatCurrency(orderTotalAmount) }}</span>
            </div>
          </div>
          <div class="summary-block prediction highlight">
            <div class="summary-item">
              <span class="label">期望利润对比 <el-tooltip content="基于当前行情价与AI预测价分别计算的毛利预期"><el-icon><InfoFilled /></el-icon></el-tooltip></span>
              <div class="value-group">
                <div class="profit-sub-item">
                  <span class="sub-label">行情总盈亏:</span>
                  <span :class="['val', orderTotalCurrentProfit >= 0 ? 'up-text' : 'down-text']">{{ formatCurrency(orderTotalCurrentProfit) }}</span>
                </div>
                <div class="profit-divider"></div>
                <div class="profit-sub-item">
                  <span class="sub-label">预测总盈亏:</span>
                  <span :class="['val', orderTotalPredictedProfit >= 0 ? 'up-text' : 'down-text']">{{ formatCurrency(orderTotalPredictedProfit) }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
      
      <template #footer>
        <div class="dialog-footer-refined">
          <el-button @click="dialogVisible = false" round>取消录入</el-button>
          <el-button type="primary" :loading="submitting" @click="handleSubmit" class="submit-btn-premium" round>
            确认并提交订单
          </el-button>
        </div>
      </template>
    </el-dialog>

    <!-- Excel/网页 导入预览对话框 -->
    <el-dialog v-model="importPreviewVisible" title="导入预览 (辅助订货)" width="1050px" append-to-body destroy-on-close>
      <el-alert
        v-if="importResults.errors.length"
        :title="`解析过程中发现 ${importResults.errors.length} 处格式错误，请检查文件。`"
        type="error"
        show-icon
        style="margin-bottom: 16px"
      />

      <el-tabs v-model="importActiveTab">
        <el-tab-pane :label="`匹配成功 (${importResults.existing.length})`" name="existing">
          <el-table :data="importResults.existing" max-height="450" border stripe size="small">
            <el-table-column prop="product_name" label="系统商品" min-width="130" fixed />
            <el-table-column label="批发价" width="90" align="right">
              <template #default="{ row }">
                <el-input-number 
                  v-model="row.purchase_price" 
                  :min="0" :precision="2" :controls="false"
                  size="small"
                  style="width: 80px"
                />
              </template>
            </el-table-column>
            <el-table-column label="当前价" width="85" align="right">
              <template #default="{ row }">
                <span v-if="row.current_price != null">{{ formatCurrency(row.current_price) }}</span>
                <span v-else class="text-gray">-</span>
              </template>
            </el-table-column>
            <el-table-column label="预测价" width="85" align="right">
              <template #default="{ row }">
                <span v-if="row.predicted_price != null" :class="getTrendClass({current_price: row.current_price, predicted_price: row.predicted_price} as any)">
                  {{ formatCurrency(row.predicted_price) }}
                </span>
                <span v-else class="text-gray">-</span>
              </template>
            </el-table-column>
            <el-table-column label="单件盈亏" width="140" align="center">
              <template #header>
                <div class="header-multi">
                  <div>单件盈亏</div>
                  <div class="text-gray small">当前 / 预测</div>
                </div>
              </template>
              <template #default="{ row }">
                <div class="unit-profit-row">
                  <span v-if="row.current_price != null" :class="['unit-profit', getProfitClass(row.current_price, row.purchase_price)]">
                    {{ (row.current_price - row.purchase_price) >= 0 ? '+' : '' }}{{ formatCurrency(row.current_price - row.purchase_price) }}
                  </span>
                  <span v-else class="text-gray">-</span>
                  <span class="sep">/</span>
                  <span v-if="row.predicted_price != null" :class="['unit-profit', getProfitClass(row.predicted_price, row.purchase_price)]">
                    {{ (row.predicted_price - row.purchase_price) >= 0 ? '+' : '' }}{{ formatCurrency(row.predicted_price - row.purchase_price) }}
                  </span>
                  <span v-else class="text-gray">-</span>
                  <!-- 亏损商品的问号提示 -->
                  <el-popover
                    v-if="isLossItem(row)"
                    placement="left"
                    :width="360"
                    trigger="hover"
                    :show-after="200"
                    popper-class="loss-hint-popover"
                  >
                    <template #reference>
                      <el-icon class="loss-hint-icon"><QuestionFilled /></el-icon>
                    </template>
                    <div class="loss-hint-content">
                      <div class="loss-hint-header">
                        <span class="loss-icon">⚠️</span>
                        <span class="loss-title">亏损分析</span>
                      </div>
                      <!-- 当前商品信息 -->
                      <div class="loss-current-item">
                        <div class="loss-item-name">{{ row.product_name }}</div>
                        <div class="loss-item-detail">
                          <span>批发价：<b>{{ formatCurrency(row.purchase_price) }}</b></span>
                          <span v-if="row.current_price != null">当前价：<b>{{ formatCurrency(row.current_price) }}</b></span>
                          <span v-if="row.predicted_price != null">预测价：<b>{{ formatCurrency(row.predicted_price) }}</b></span>
                        </div>
                        <div class="loss-item-profit">
                          <span v-if="row.current_price != null" class="loss-amount">
                            单件亏损：<b class="text-red">{{ formatCurrency(row.current_price - row.purchase_price) }}</b>
                          </span>
                        </div>
                      </div>
                      <!-- 盈亏替代商品 -->
                      <div class="loss-alternatives" v-if="getSimilarProfitableItems(row) as any">
                        <div class="loss-alt-title">💡 盈利替代建议 (最多10条)</div>
                        <template v-if="(getSimilarProfitableItems(row) as any).items.length > 0">
                          <!-- 如果没有核心价位的推荐，显示提示文案 -->
                          <div v-if="!(getSimilarProfitableItems(row) as any).hasNear" class="loss-no-near-hint">
                            同价位暂无盈利商品，已扩大价格范围为您推荐：
                          </div>
                          <div class="loss-alt-list">
                            <div
                              v-for="alt in (getSimilarProfitableItems(row) as any).items"
                              :key="alt.product_id"
                              class="loss-alt-item"
                            >
                              <span class="alt-range-tag">{{ alt.range }}</span>
                              <span class="alt-name" :title="alt.product_name">{{ alt.product_name }}</span>
                              <span class="alt-price">¥{{ alt.purchase_price }}</span>
                              <span class="alt-profit up">+{{ formatCurrency(alt.unit_profit) }}/件</span>
                            </div>
                          </div>
                        </template>
                        <div v-else class="loss-no-alt">
                          暂无在该订单中找到盈利的替代商品
                        </div>
                      </div>
                    </div>
                  </el-popover>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="quantity" label="可用量" width="70" align="center">
              <template #default="{ row }">
                <span class="text-primary bold">{{ row.quantity || 0 }}</span>
              </template>
            </el-table-column>
            <el-table-column label="订购量" width="100" align="center">
              <template #default="{ row }">
                <el-input-number 
                  v-model="row.order_quantity" 
                  :min="0"
                  size="small" 
                  controls-position="right"
                  style="width: 85px"
                />
              </template>
            </el-table-column>
            <el-table-column label="总盈亏" width="140" align="right">
              <template #header>
                <div class="header-multi">
                  <div>总盈亏</div>
                  <div class="text-gray small">当前 | 预测</div>
                </div>
              </template>
              <template #default="{ row }">
                <div class="profit-stack">
                  <div v-if="row.current_price != null" :class="['profit-val', getProfitClass(row.current_price, row.purchase_price)]">
                    {{ formatCurrency(calcProfit(row.current_price, row.purchase_price, row.order_quantity)) }}
                  </div>
                  <div v-if="row.predicted_price != null" :class="['profit-val small', getProfitClass(row.predicted_price, row.purchase_price)]">
                    {{ formatCurrency(calcProfit(row.predicted_price, row.purchase_price, row.order_quantity)) }}
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="小计" width="100" align="right">
              <template #default="{ row }">
                <span class="subtotal">{{ formatCurrency(row.purchase_price * row.order_quantity) }}</span>
              </template>
            </el-table-column>
          </el-table>
          
          <!-- 汇总信息 -->
          <div class="import-summary-bar">
            <div class="summary-item">
              <span class="label">合计金额:</span>
              <span class="value">{{ formatCurrency(importResults.existing.reduce((s, i) => s + (i.purchase_price * i.order_quantity), 0)) }}</span>
            </div>
            <div class="summary-item">
              <span class="label">行情总盈亏:</span>
              <span :class="['value', getProfitClass(totalCurrentProfit, 0)]">{{ formatCurrency(totalCurrentProfit) }}</span>
            </div>
            <div class="summary-item highlight">
              <span class="label">预测总盈亏:</span>
              <span :class="['value', getProfitClass(totalPredictedProfit, 0)]">{{ formatCurrency(totalPredictedProfit) }}</span>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`未匹配商品 (${importResults.missing.length})`" name="missing">
          <el-alert
            title="以下商品在系统中未找到，请手动关联或在商品管理中添加后再导入。"
            type="warning"
            :closable="false"
            style="margin-bottom: 12px"
          />
          <el-table :data="importResults.missing" max-height="400" border size="small">
            <el-table-column prop="row" label="行" width="60" align="center" />
            <el-table-column label="导入名称/编号" min-width="180">
              <template #default="{ row }">
                <div>{{ row.raw_name || '-' }}</div>
                <div class="text-gray small">{{ row.raw_code }}</div>
              </template>
            </el-table-column>
            <el-table-column label="手动关联系统商品" min-width="250">
              <template #default="{ row, $index }">
                <el-select
                  v-model="row.manual_id"
                  placeholder="搜索并选择系统商品"
                  filterable
                  clearable
                  :filter-method="handleFilter"
                  style="width: 100%"
                  @change="(val: number) => confirmManualMatch(val, row, $index)"
                  @visible-change="handleVisibleChange"
                  size="small"
                >
                  <el-option
                    v-for="p in filteredProducts"
                    :key="p.id"
                    :label="getProductLabel(p)"
                    :value="p.id"
                  />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="导入价格" width="120" align="right">
              <template #default="{ row }">
                {{ formatCurrency(row.purchase_price) }}
              </template>
            </el-table-column>
            <el-table-column label="可用量" width="90" align="center">
              <template #default="{ row }">
                <span class="text-info">{{ row.quantity }}</span>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane v-if="importResults.errors.length" label="格式解析错误" name="errors">
          <div class="error-log">
            <div v-for="(err, idx) in importResults.errors" :key="idx" class="error-item">
              {{ err }}
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>

      <template #footer>
        <el-button @click="clearImportResults" type="danger" plain style="float: left;">清空已同步数据</el-button>
        <el-button @click="importPreviewVisible = false">最小化预览</el-button>
        <el-button 
          type="primary" 
          :disabled="importResults.existing.length === 0" 
          @click="startBatchImport"
        >
          查看待进货并转入录入表单 ({{ importResults.existing.length }}项)
        </el-button>
      </template>
    </el-dialog>

    <!-- 订货方案展示对话框 -->
    <el-dialog v-model="planDialogVisible" title="导出订货方案" width="500px" append-to-body destroy-on-close>
      <div class="ordering-plan-box" style="padding: 10px 0;">
        <div class="notice-bar" style="margin-bottom: 12px; font-size: 13px; color: #666;">
          <el-icon style="vertical-align: middle; margin-right: 4px;"><InfoFilled /></el-icon>
          您可以直接复制下方文本到微信或订货平台备注中。
        </div>
        <el-input
          type="textarea"
          :rows="12"
          v-model="planContent"
          readonly
          resize="none"
          style="font-family: monospace;"
        />
        <div class="plan-actions" style="margin-top: 20px; text-align: right;">
          <el-button type="primary" @click="copyPlan" size="large" style="width: 120px;">一键复制</el-button>
          <el-button @click="planDialogVisible = false" size="large">关闭窗口</el-button>
        </div>
      </div>
    </el-dialog>

    <!-- 平台定单助手抽屉 -->
    <el-drawer
      v-model="webAssistantVisible"
      title="卷烟订货平台助手 (内嵌版)"
      size="95%"
      direction="rtl"
      destroy-on-close
      class="web-assistant-drawer"
    >
      <template #header>
        <div class="drawer-header-custom">
          <span class="title">辅助订货助手 ({{ platformUrl }})</span>
          <div class="actions">
            <el-button type="primary" link @click="() => { const iframe = $refs.assistantIframe as HTMLIFrameElement; if(iframe) iframe.src = platformUrl }">
              <el-icon><Refresh /></el-icon> 刷新页面
            </el-button>
            <el-button type="success" :loading="capturing" @click="handleCaptureOrder">
              <el-icon><MagicStick /></el-icon> 智能捕捉定单数据
            </el-button>
            <el-button @click="webAssistantVisible = false">最小化</el-button>
          </div>
        </div>
      </template>
      
      <div class="assistant-content">
        <div class="notice-bar">
          <el-icon><InfoFilled /></el-icon>
          <span>操作引导：请在下方窗口中登录并进入“定单预览/详情”页面，然后点击上方的“智能捕捉”按钮即可同步数据。</span>
        </div>
        <iframe 
          :src="platformUrl" 
          ref="assistantIframe"
          class="assistant-iframe"
          frameborder="0"
          allow="cross-origin-isolated"
        ></iframe>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.purchases-page {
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
  font-size: 12px;
  color: var(--text-tertiary);
  margin-bottom: 8px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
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

.stat-card-premium .value.up { color: #10b981; }
.stat-card-premium .value.down { color: #ef4444; }

.stat-card-premium .sub-value {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-tertiary);
  background: #f1f5f9;
  padding: 2px 8px;
  border-radius: 10px;
}

.stat-card-premium.spending .stat-icon-wrapper { background: linear-gradient(135deg, #6366f1 0%, #4f46e5 100%); color: white; }
.stat-card-premium.profit .stat-icon-wrapper { background: linear-gradient(135deg, #10b981 0%, #059669 100%); color: white; }
.stat-card-premium.predict .stat-icon-wrapper { background: linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%); color: white; }
.stat-card-premium.orders .stat-icon-wrapper { background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); color: white; }

.action-search-bar-refined {
  padding: 24px;
  background: white;
  border-radius: 20px;
  margin-bottom: 32px;
  border: 1px solid rgba(0, 0, 0, 0.04);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.02);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.search-left .compact-form :deep(.el-form-item) {
  margin-bottom: 0;
  margin-right: 24px;
}

.glass-btn {
  background: #f8fafc;
  border-color: #e2e8f0;
  color: #475569;
  border-radius: 12px;
}

.rich-list-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.purchase-order-card {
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

.purchase-order-card:hover {
  transform: translateX(6px);
  box-shadow: 8px 12px 30px rgba(0, 0, 0, 0.06);
  border-color: rgba(99, 102, 241, 0.2);
}

.accent-strip {
  width: 6px;
  flex-shrink: 0;
}
.accent-strip.success { background: linear-gradient(to bottom, #10b981, #34d399); }
.accent-strip.primary { background: linear-gradient(to bottom, #6366f1, #8b5cf6); }

.card-body {
  flex: 1;
  padding: 24px;
  display: flex;
  align-items: center;
}

.order-info-main {
  flex: 1;
  min-width: 0;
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
  margin-bottom: 16px;
}

.meta-box {
  display: flex;
  align-items: center;
  gap: 6px;
}

.order-id { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }

.item-preview-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pill {
  background: #f1f5f9;
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 12px;
  color: #475569;
  font-weight: 600;
}

.pill small { color: #94a3b8; margin-left: 2px; }

.pill-more {
  background: #f8fafc;
  padding: 4px;
  font-size: 11px;
  color: #94a3b8;
  font-weight: 700;
}

.order-stats-compact {
  display: flex;
  gap: 40px;
  padding: 0 40px;
  border-right: 1px solid #f1f5f9;
}

.compact-stat {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  min-width: 100px;
}

.compact-stat .label {
  font-size: 11px;
  color: var(--text-tertiary);
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 4px;
}

.compact-stat .value {
  font-size: 18px;
  font-weight: 800;
  color: var(--text-primary);
}

.compact-stat .value.profit-plus { color: #10b981; }
.compact-stat .value.profit-minus { color: #ef4444; }

.item-actions {
  padding-left: 40px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 160px;
}

.more-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
}

:deep(.detail-dialog), :deep(.order-form-dialog) {
  border-radius: 24px;
  overflow: hidden;
}

:deep(.el-dialog__header) {
  margin: 0;
  padding: 24px 32px;
  background: #f8fafc;
  border-bottom: 1px solid #f1f5f9;
}

/* -------------------------------------------------------------------------- */
/*                                LUXURY THEME                                */
/* -------------------------------------------------------------------------- */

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
  left: 0; top: 0; bottom: 0;
  width: 6px;
  background: linear-gradient(to bottom, #6366f1, #a855f7);
}

.meta-item .label {
  font-size: 11px;
  color: #64748b;
  text-transform: uppercase;
  margin-bottom: 4px;
}

.meta-item .value {
  font-size: 15px;
  font-weight: 700;
  color: #1e293b;
}

.status-badge {
  padding: 6px 14px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 800;
  margin-left: auto;
}
.status-badge.completed { background: #ecfdf5; color: #10b981; }
.status-badge.pending { background: #fff7ed; color: #f97316; }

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

.icon-box {
  width: 48px; height: 48px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
}

.icon-box.blue { background: #eff6ff; color: #3b82f6; }
.icon-box.warning { background: #fff7ed; color: #f97316; }

.glass-stat-card.highlight.up { border-color: #bbf7d0; background: #f0fdf4; }
.glass-stat-card.highlight.up .icon-box { background: #10b981; color: white; }
.glass-stat-card.highlight.up .value { color: #065f46; }

.glass-stat-card.highlight.down { border-color: #fed7aa; background: #fff7ed; }
.glass-stat-card.highlight.down .icon-box { background: #f97316; color: white; }
.glass-stat-card.highlight.down .value { color: #9a3412; }

.premium-note-box {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 16px 24px;
  background: #f8fafc;
  border-radius: 16px;
  margin-bottom: 24px;
  border: 1px solid #f1f5f9;
}

.note-content { display: flex; flex-direction: column; flex: 1; }
.note-label { font-size: 11px; font-weight: 700; color: #64748b; margin-bottom: 4px; }
.note-text { font-size: 14px; color: #334155; line-height: 1.6; }

.embedded-note-input :deep(.el-input__wrapper) {
  background: transparent !important;
  box-shadow: none !important;
  padding: 0;
  border-bottom: 1px dashed #e2e8f0;
  border-radius: 0;
}

/* 进货录入页脚汇总栏 */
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

.summary-block {
  display: flex;
  gap: 40px;
}

.summary-block.info { flex: 1; }
.summary-block.finance { 
  flex: 1; 
  justify-content: center;
  border-left: 1px solid #e2e8f0;
  border-right: 1px solid #e2e8f0;
}
.summary-block.prediction { flex: 1.5; justify-content: flex-end; }

.summary-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.summary-item .label {
  font-size: 11px;
  font-weight: 700;
  color: #64748b;
  text-transform: uppercase;
  display: flex;
  align-items: center;
  gap: 4px;
}

.summary-item .value {
  font-size: 20px;
  font-weight: 800;
  color: #1e293b;
}

.value-group {
  display: flex;
  align-items: center;
  gap: 20px;
}

.profit-sub-item {
  display: flex;
  flex-direction: column;
}

.profit-sub-item .sub-label {
  font-size: 10px;
  color: #94a3b8;
  margin-bottom: 2px;
}

.profit-sub-item .val {
  font-size: 16px;
  font-weight: 800;
}

.profit-divider {
  width: 1px;
  height: 24px;
  background: #e2e8f0;
}

.up-text { color: #ef4444; }
.down-text { color: #10b981; }

.subtotal-text { font-size: 15px; font-weight: 800; color: #1e293b; }
.main-price { font-size: 24px !important; color: #6366f1 !important; }

.detail-stats-grid { margin-bottom: 32px; }

.premium-table {
  border-radius: 16px !important;
  overflow: hidden;
  border: 1px solid #f1f5f9;
}

.dialog-footer-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

/* 辅助订货导入预览专属颜色：盈蓝色、亏红色 */
.profit-val.up, .import-summary-bar .summary-item .value.up {
  color: #3b82f6 !important; /* 盈蓝色 */
}
.profit-val.down, .import-summary-bar .summary-item .value.down {
  color: #ef4444 !important; /* 亏红色 */
}
.profit-val.neutral, .import-summary-bar .summary-item .value.neutral {
  color: #64748b !important; /* 中性灰 */
}

.limit-setter {
  display: flex !important;
  align-items: center;
  gap: 8px;
}

.glass-stat-card.quota-error {
  background: rgba(239, 68, 68, 0.1) !important;
  border-color: rgba(239, 68, 68, 0.2) !important;
}

.glass-stat-card.quota-error .value {
  color: #ef4444 !important;
}

.section-title-with-extra {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 24px;
}

.section-title-with-extra .left-parts {
  display: flex;
  align-items: center;
}

:deep(.selected-row) {
  background-color: rgba(59, 130, 246, 0.08) !important;
}

:deep(.selected-row td) {
  background-color: transparent !important;
}

.profit-stack {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.profit-val {
  font-weight: 700;
  font-family: 'Outfit', sans-serif;
}
.profit-val.small {
  font-size: 11px;
  opacity: 0.8;
}

/* 单件盈亏行 */
.unit-profit-row {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  font-size: 12px;
}
.unit-profit-row .sep {
  color: #cbd5e1;
  font-size: 11px;
}
.unit-profit {
  font-weight: 600;
  font-family: 'Outfit', sans-serif;
}
.unit-profit.up {
  color: #3b82f6 !important;
}
.unit-profit.down {
  color: #ef4444 !important;
}
.unit-profit.neutral {
  color: #64748b !important;
}

.import-summary-bar {
  margin-top: 16px;
  padding: 16px;
  background: #f8fafc;
  border-radius: 12px;
  display: flex;
  gap: 32px;
  justify-content: flex-end;
}

.import-summary-bar .summary-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.import-summary-bar .summary-item .label {
  font-size: 13px;
  color: #64748b;
}

.import-summary-bar .summary-item .value {
  font-size: 18px;
  font-weight: 850;
}

.import-summary-bar .summary-item.highlight .value {
  color: #6366f1;
}

/* 亏损商品问号图标 */
.loss-hint-icon {
  color: #f59e0b;
  font-size: 14px;
  cursor: help;
  margin-left: 2px;
  flex-shrink: 0;
  transition: color 0.2s;
}
.loss-hint-icon:hover {
  color: #ef4444;
}

/* 亏损分析弹窗内容 */
.loss-hint-content {
  font-size: 13px;
  line-height: 1.6;
}
.loss-hint-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 700;
  color: #ef4444;
  margin-bottom: 10px;
  padding-bottom: 8px;
  border-bottom: 1px solid #fee2e2;
}
.loss-current-item {
  background: #fef2f2;
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 10px;
}
.loss-item-name {
  font-weight: 700;
  font-size: 13px;
  color: #1e293b;
  margin-bottom: 4px;
}
.loss-item-detail {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: #475569;
}
.loss-item-detail b {
  font-weight: 700;
  color: #1e293b;
}
.loss-item-profit {
  margin-top: 4px;
  font-size: 12px;
}
.text-red {
  color: #ef4444 !important;
  font-weight: 700;
}
.loss-alternatives {
  margin-top: 4px;
}
.loss-alt-title {
  font-size: 12px;
  font-weight: 700;
  color: #3b82f6;
  margin-bottom: 6px;
}
.loss-no-near-hint {
  font-size: 11px;
  color: #f59e0b;
  background: #fffbeb;
  padding: 4px 8px;
  border-radius: 4px;
  margin-bottom: 8px;
  border: 1px dashed #fcd34d;
}
.loss-alt-list {
  max-height: 280px;
  overflow-y: auto;
  padding-right: 4px;
}
/* 自定义滚动条样式 */
.loss-alt-list::-webkit-scrollbar {
  width: 4px;
}
.loss-alt-list::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 4px;
}

.loss-alt-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 8px;
  background: #f0f9ff;
  border-radius: 6px;
  margin-bottom: 4px;
  font-size: 11px;
}
.alt-range-tag {
  font-size: 9px;
  padding: 1px 4px;
  border-radius: 3px;
  background: #dbeafe;
  color: #1d4ed8;
  font-weight: 700;
  white-space: nowrap;
}
.loss-alt-item .alt-name {
  flex: 1;
  font-weight: 600;
  color: #1e293b;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.loss-alt-item .alt-price {
  color: #64748b;
  font-size: 10px;
}
.loss-alt-item .alt-profit {
  font-weight: 700;
  font-family: 'Outfit', sans-serif;
}
.loss-alt-item .alt-profit.up {
  color: #3b82f6;
}
.loss-no-alt {
  font-size: 12px;
  color: #94a3b8;
  text-align: center;
  padding: 8px;
  background: #f8fafc;
  border-radius: 6px;
}
</style>

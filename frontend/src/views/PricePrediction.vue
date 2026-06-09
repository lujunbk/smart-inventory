<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElLoading, ElMessageBox } from 'element-plus'
import { priceApi, productApi } from '@/api'
import { useStoreStore } from '@/stores/store'
import { watch } from 'vue'

const storeStore = useStoreStore()
import { useProductFilter } from '@/composables/use-product-filter'
import { Plus, Refresh, Upload, Delete, Top, Bottom, TrendCharts } from '@element-plus/icons-vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart, ScatterChart } from 'echarts/charts'
import {
  TitleComponent,
  TooltipComponent,
  GridComponent,
  DatasetComponent,
  TransformComponent,
  LegendComponent
} from 'echarts/components'

use([
  CanvasRenderer,
  LineChart,
  ScatterChart,
  TitleComponent,
  TooltipComponent,
  GridComponent,
  DatasetComponent,
  TransformComponent,
  LegendComponent
])

interface Product {
  id: number
  code: string
  name: string
  alias?: string
}

interface PredictionSummary {
  product_id: number
  product_name: string
  product_code: string
  current_price?: number
  predicted_price?: number
  confidence_score?: number
  trend?: string
  price_diff_percent?: number
  data_points: number
  buy_score?: number
  hasData: boolean
}

interface PredictionDetail {
  product_id: number
  product_name: string
  current_price?: number
  predicted_price?: number
  confidence_score?: number
  trend?: string
  volatility?: string
  price_diff?: number
  price_diff_percent?: number
  suggestion?: string
  data_points: number
  daily_change_pct?: number
  buy_score?: number
  message?: string
  history_prices: { date: string; price: number }[]
}

interface PriceItem {
  key: number
  product_id: number | undefined
  price: number | undefined
}

const loading = ref(false)
const products = ref<Product[]>([])
const predictions = ref<PredictionSummary[]>([])

// 文件上传 Ref
const importInput = ref<any>(null)

// 添加价格对话框
const priceDialogVisible = ref(false)
const submitting = ref(false)
const priceItems = ref<PriceItem[]>([])

// 详情对话框
const detailDialogVisible = ref(false)
const detailLoading = ref(false)
const selectedPrediction = ref<PredictionDetail | null>(null)

// 导入预览状态
const importPreviewVisible = ref(false)
const importActiveTab = ref('existing')
const importResults = reactive({
  existing: [] as any[],
  missing: [] as any[],
  errors: [] as any[]
})

const batchForm = reactive({
  record_date: '',
  note: ''
})
let itemKeyCounter = 0

// 搜索栏的商品筛选
const { 
  filteredProducts: searchFilteredProducts, 
  handleFilter: handleSearchFilter, 
  handleVisibleChange: handleSearchVisibleChange,
  getProductLabel: getSearchProductLabel
} = useProductFilter(products)

// 弹窗表单的商品筛选
const { 
  filteredProducts: formFilteredProducts, 
  handleFilter: handleFormFilter, 
  handleVisibleChange: handleFormVisibleChange, 
  getProductLabel: getFormProductLabel
} = useProductFilter(products)

// 查询参数
const queryParams = reactive({
  product_id: undefined as number | undefined
})

/**
 * 根据搜索条件过滤预测列表（前端过滤）
 */
const filteredPredictionList = computed(() => {
  if (!queryParams.product_id) {
    return predictions.value
  }
  return predictions.value.filter(item => item.product_id === queryParams.product_id)
})


// 获取今日日期字符串
function getTodayString(): string {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const route = useRoute()

onMounted(() => {
  loadAllPredictions()
  loadProducts()
  
  // 处理外部跳转过来的商品ID
  if (route.query.id) {
    queryParams.product_id = Number(route.query.id)
  }
})

watch(() => storeStore.currentStoreId, () => {
  loadAllPredictions()
  loadProducts()
})

/**
 * 加载商品列表（供添加价格记录选择使用）
 */
async function loadProducts() {
  try {
    const res: any = await productApi.getList({ page_size: 1000, store_id: storeStore.currentStoreId })
    products.value = res.items || []
  } catch (error) {
    console.error(error)
  }
}

/**
 * 批量加载所有商品的预测数据
 * 使用 predict-all 接口一次性获取，避免逐个请求
 */
async function loadAllPredictions() {
  loading.value = true
  try {
    const res: any = await priceApi.getAllPredictions({ store_id: storeStore.currentStoreId })
    const items = res.items || []
    
    predictions.value = items.map((item: any) => ({
      product_id: item.product_id,
      product_name: item.product_name,
      product_code: item.product_code,
      current_price: item.current_price,
      predicted_price: item.predicted_price,
      confidence_score: item.confidence_score,
      trend: item.trend,
      price_diff_percent: item.price_diff_percent,
      data_points: item.data_points || 0,
      buy_score: item.buy_score,
      hasData: !!item.predicted_price
    } as PredictionSummary))
    
    // 按有预测数据的在前，然后按商品名称排序
    predictions.value.sort((a, b) => {
      if (a.hasData && !b.hasData) return -1
      if (!a.hasData && b.hasData) return 1
      return a.product_name.localeCompare(b.product_name)
    })
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}

async function viewDetail(item: PredictionSummary) {
  detailDialogVisible.value = true
  detailLoading.value = true
  selectedPrediction.value = null
  
  try {
    const res: any = await priceApi.getPrediction(item.product_id, { store_id: storeStore.currentStoreId })
    selectedPrediction.value = {
      ...res,
      product_name: item.product_name
    }
  } catch (error) {
    ElMessage.error('获取预测详情失败')
  } finally {
    detailLoading.value = false
  }
}

function createNewItem(productId?: number): PriceItem {
  const item: PriceItem = {
    key: ++itemKeyCounter,
    product_id: productId,
    price: undefined
  }
  
  // 如果指定了商品，尝试自动填价
  if (productId) {
    const prediction = predictions.value.find(p => p.product_id === productId)
    if (prediction && prediction.current_price) {
      item.price = prediction.current_price
    }
  }
  
  return item
}

function openPriceDialog(productId?: number) {
  batchForm.record_date = getTodayString()
  batchForm.note = ''
  priceItems.value = [createNewItem(productId)]
  priceDialogVisible.value = true
}

function addPriceItem() {
  priceItems.value.push(createNewItem())
}

function removePriceItem(index: number) {
  if (priceItems.value.length > 1) {
    priceItems.value.splice(index, 1)
  }
}

function onProductSelect(row: PriceItem) {
  if (row.product_id) {
    // 自动填写当前价格
    const prediction = predictions.value.find(p => p.product_id === row.product_id)
    if (prediction && prediction.current_price) {
      row.price = prediction.current_price
    } else {
      row.price = undefined
    }
  }
}

async function handlePriceSubmit() {
  if (!batchForm.record_date) {
    ElMessage.warning('请选择日期')
    return
  }

  // 验证
  const validItems = priceItems.value.filter(
    item => item.product_id && item.price
  )
  
  if (validItems.length === 0) {
    ElMessage.warning('请至少添加一个有效的记录')
    return
  }
  
  // 检查不完整
  const incomplete = priceItems.value.some(
    item => (item.product_id || item.price) && !(item.product_id && item.price)
  )
  if (incomplete) {
    ElMessage.warning('请完善信息或删除空行')
    return
  }
  
  try {
    const res: any = await priceApi.createRecordBatch({
      store_id: storeStore.currentStoreId,
      items: validItems.map(item => ({
        product_id: item.product_id,
        price: item.price,
        record_date: batchForm.record_date,
        store_id: storeStore.currentStoreId,
        note: batchForm.note
      }))
    })
    
    ElMessage.success(res.message || `成功添加 ${res.success_count} 条记录`)
    priceDialogVisible.value = false
    
    // 刷新列表
    loadAllPredictions()
    
    // 如果详情对话框打开，刷新详情
    if (detailDialogVisible.value && selectedPrediction.value) {
      // 检查已添加的记录中是否包含当前详情的商品
      const hasCurrentProduct = validItems.some(item => item.product_id === selectedPrediction.value?.product_id)
      if (hasCurrentProduct) {
        const item = predictions.value.find(p => p.product_id === selectedPrediction.value?.product_id)
        if (item) {
          viewDetail(item)
        }
      }
    }
  } catch (error) {
    // 错误已处理
  }
}

/**
 * 处理文件解析并预览 (Excel 或 CSV)
 */
async function handleImport(event: any) {
  const file = event.target.files[0]
  if (!file) return
  
  const loadingInstance = ElLoading.service({ text: '正在解析文件...' })
  try {
    const res: any = await priceApi.parseFile(file)
    
    importResults.existing = res.existing || []
    importResults.missing = res.missing || []
    importResults.errors = res.errors || []
    
    if (importResults.existing.length > 0 || importResults.missing.length > 0) {
      importPreviewVisible.value = true
      importActiveTab.value = importResults.existing.length > 0 ? 'existing' : 'missing'
    } else {
      const errorDetail = res.errors?.join('\n') || '未发现有效数据'
      ElMessageBox.alert(errorDetail, '导入解析失败', { type: 'error' })
    }
  } catch (error) {
    console.error(error)
  } finally {
    loadingInstance.close()
    event.target.value = ''
  }
}

/**
 * 手动匹配：当导入无法自动识别商品时，允许用户手动选择
 */
function confirmManualMatch(productId: number, row: any, index: number) {
  const product = products.value.find(p => p.id === productId)
  if (!product) return

  // 1. 构建匹配后的数据项
  const matchedItem = {
    ...row,
    product_id: product.id,
    product_name: product.name,
    product_code: product.code
  }

  // 2. 从“找不到”列表中移除
  importResults.missing.splice(index, 1)

  // 3. 加入“已存在”列表
  importResults.existing.push(matchedItem)
  
  // 4. 按原始行号排序，方便用户查找
  importResults.existing.sort((a, b) => a.row - b.row)
  
  ElMessage.success(`商品匹配成功：${product.name}`)
}

/**
 * 预览确认后，将现有商品填入录入表单
 */
function startBatchImport() {
  if (importResults.existing.length === 0) {
    ElMessage.warning('没有可导入的已存在商品')
    return
  }

  priceItems.value = importResults.existing.map((item: any) => ({
    key: ++itemKeyCounter,
    product_id: item.product_id,
    price: item.price
  }))

  const firstDate = importResults.existing.find((i: any) => i.record_date)?.record_date
  batchForm.record_date = firstDate || getTodayString()
  batchForm.note = importResults.existing.find((i: any) => i.note)?.note || ''

  importPreviewVisible.value = false
  priceDialogVisible.value = true
}

function formatCurrency(num?: number): string {
  if (num === undefined || num === null) return '-'
  return `¥${num.toLocaleString('zh-CN', { minimumFractionDigits: 2 })}`
}

function getTrendLabel(trend?: string): string {
  const map: Record<string, string> = {
    up: '上涨',
    down: '下跌',
    stable: '平稳'
  }
  return trend ? map[trend] || trend : '-'
}

function getTrendClass(trend?: string): string {
  if (trend === 'up') return 'trend-up'
  if (trend === 'down') return 'trend-down'
  return 'trend-stable'
}

function getTrendType(trend?: string): string {
  if (trend === 'up') return 'success'
  if (trend === 'down') return 'danger'
  return 'info'
}

function getConfidenceType(score?: number): string {
  if (!score) return 'info'
  if (score >= 70) return 'success'
  if (score >= 40) return 'warning'
  return 'danger'
}

function getBuyScoreType(score?: number): string {
  if (score === undefined) return 'info'
  if (score >= 80) return 'success'
  if (score >= 50) return 'warning'
  return 'danger'
}

// 图表配置
const chartOptions = computed(() => {
  if (!selectedPrediction.value || !selectedPrediction.value.history_prices.length) return null

  const history = selectedPrediction.value.history_prices
  const dates = history.map(h => h.date)
  const prices = history.map((h: any) => h.price)
  const ma7Series = history.map((h: any) => h.ma7 || h.price)

  // 如果有预测价，延长 X 轴以便显示预测点
  const displayDates = [...dates]
  const displayRealPrices = [...prices]
  const displayMa7 = [...ma7Series]

  if (selectedPrediction.value.predicted_price) {
    const lastDate = new Date(dates[dates.length - 1])
    lastDate.setDate(lastDate.getDate() + 7) // 预测一周后
    displayDates.push(lastDate.toISOString().split('T')[0])
    displayRealPrices.push(null) // 实际价格到今天截止
    displayMa7.push(null) 
  }

  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(255, 255, 255, 0.98)',
      borderWidth: 0,
      padding: [12, 16],
      extraCssText: 'box-shadow: 0 10px 30px rgba(0,0,0,0.12); border-radius: 12px;',
      textStyle: { color: '#1e293b', fontSize: 13 },
      formatter: (params: any[]) => {
        let res = `<div style="font-weight:800;margin-bottom:8px;font-size:14px;color:#64748b;">${params[0].axisValue}</div>`
        params.forEach(p => {
          if (p.value !== null && p.value !== undefined) {
            res += `<div style="display:flex;align-items:center;justify-content:space-between;gap:24px;margin-bottom:4px;">
                      <div style="display:flex;align-items:center;gap:8px;">
                        <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background-color:${p.color};"></span>
                        <span style="font-weight:600;">${p.seriesName}</span>
                      </div>
                      <span style="font-weight:800;font-family:monospace;">¥${Number(p.value).toLocaleString()}</span>
                    </div>`
          }
        })
        return res
      }
    },
    legend: {
      data: ['实际价格', '7日均价', '预测价格'],
      bottom: 0,
      icon: 'circle',
      itemGap: 24,
      textStyle: { fontWeight: 600, color: '#64748b' }
    },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '10%', containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: displayDates,
      axisLine: { lineStyle: { color: '#f1f5f9' } },
      axisLabel: { color: '#94a3b8', fontWeight: 600 },
      splitLine: { show: true, lineStyle: { color: '#f1f5f9', type: 'dashed' } }
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLine: { show: false },
      splitLine: { lineStyle: { type: 'dashed', color: '#f1f5f9' } },
      axisLabel: { color: '#94a3b8', fontWeight: 600, formatter: '¥{value}' }
    },
    series: [
      {
        name: '实际价格',
        data: displayRealPrices,
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 8,
        showSymbol: false,
        itemStyle: { color: '#10b981' },
        lineStyle: { width: 4, color: '#10b981' },
        areaStyle: {
          color: {
            type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [{ offset: 0, color: 'rgba(16, 185, 129, 0.15)' }, { offset: 1, color: 'rgba(16, 185, 129, 0)' }]
          }
        }
      },
      {
        name: '7日均价',
        data: displayMa7,
        type: 'line',
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 3, color: '#94a3b8', type: 'dashed', opacity: 0.5 },
        itemStyle: { color: '#94a3b8' }
      },
      {
        name: '预测价格',
        type: 'line',
        smooth: true,
        data: [
          ...Array(dates.length - 1).fill(null),
          prices[prices.length - 1],
          selectedPrediction.value.predicted_price
        ],
        lineStyle: { width: 3, color: '#8b5cf6', type: 'dotted' },
        itemStyle: { color: '#8b5cf6' },
        showSymbol: false
      },
      {
        name: '预测点',
        type: 'scatter',
        data: [...Array(dates.length).fill(null), selectedPrediction.value.predicted_price],
        symbol: 'diamond',
        symbolSize: 14,
        itemStyle: { 
          color: '#8b5cf6',
          shadowBlur: 10,
          shadowColor: 'rgba(139, 92, 246, 0.5)'
        },
        tooltip: { show: false }
      }
    ]
  }
})
</script>

<template>
  <div class="prediction-page">
    <div class="page-header">
      <h1>价格预测</h1>
    </div>
    
    <!-- 操作栏 -->
    <!-- 搜索栏 -->
    <el-card class="search-card">
      <el-form :inline="true">
        <el-form-item label="商品">
          <el-select
            v-model="queryParams.product_id"
            placeholder="搜索名称/编号/别名"
            filterable
            :filter-method="handleSearchFilter"
            clearable
            style="width: 250px"
            @visible-change="handleSearchVisibleChange"
          >
            <el-option
              v-for="p in searchFilteredProducts"
              :key="p.id"
              :label="getSearchProductLabel(p)"
              :value="p.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button @click="loadAllPredictions" :loading="loading">
            <el-icon><Refresh /></el-icon> 刷新数据
          </el-button>
        </el-form-item>
        <el-form-item style="margin-left: auto;">
          <el-button-group>
            <el-button type="primary" @click="openPriceDialog()">
              <el-icon><Plus /></el-icon> 批量添加
            </el-button>
            <el-button type="success" @click="importInput.click()">
              <el-icon><Upload /></el-icon> 导入 Excel/CSV
            </el-button>
          </el-button-group>
          
          <!-- 隐藏文件上传 -->
          <input type="file" ref="importInput" style="display: none" accept=".xlsx,.xls,.csv" @change="handleImport">
        </el-form-item>
      </el-form>
    </el-card>
    
    <!-- 预测列表: 使用 Rich Card List 样式 -->
    <div class="rich-list-container" v-loading="loading">
      <div v-for="item in filteredPredictionList" :key="item.product_id" class="rich-list-item">
        <!-- 趋势状态指示条 -->
        <div :class="['status-strip', getTrendType(item.trend)]"></div>

        <div class="item-main-info">
          <div class="item-header">
            <span class="item-title">{{ item.product_name }}</span>
            <el-tag v-if="item.trend" :type="getTrendType(item.trend)" size="small">
              {{ getTrendLabel(item.trend) }}
              <el-icon v-if="item.trend === 'up'"><Top /></el-icon>
              <el-icon v-else-if="item.trend === 'down'"><Bottom /></el-icon>
            </el-tag>
            <el-tag v-else type="info" size="small">暂无趋势</el-tag>
          </div>

          <div class="item-meta">
            <span>编号: <strong>{{ item.product_code }}</strong></span>
            <span>数据点: <strong>{{ item.data_points }}</strong></span>
          </div>

          <!-- 预测面板 -->
          <div class="metric-section">
            <div class="metric-item">
              <span class="metric-label">当前价格</span>
              <span class="metric-value">{{ item.current_price ? formatCurrency(item.current_price) : '-' }}</span>
            </div>
            <div class="metric-item">
              <span class="metric-label">预测价格</span>
              <span :class="['metric-value highlight', getTrendClass(item.trend)]" style="color: var(--primary-color)">
                {{ item.predicted_price ? formatCurrency(item.predicted_price) : '计算中...' }}
              </span>
            </div>
            <div class="metric-item">
              <span class="metric-label">预期涨跌幅</span>
              <span :class="['metric-value', getTrendClass(item.trend)]">
                {{ item.price_diff_percent != null ? (item.price_diff_percent > 0 ? '+' : '') + item.price_diff_percent.toFixed(1) + '%' : '-' }}
              </span>
            </div>
            <div class="metric-item">
              <span class="metric-label">模型置信度</span>
              <div class="confidence-box">
                <span :class="['metric-value', getConfidenceType(item.confidence_score)]">
                  {{ item.confidence_score ? item.confidence_score + '%' : '-' }}
                </span>
              </div>
            </div>
            <div class="metric-item">
              <span class="metric-label">进货准备度</span>
              <div class="buy-score-box">
                <el-progress 
                  type="dashboard" 
                  :percentage="item.buy_score || 0" 
                  :width="42" 
                  :stroke-width="4"
                  :color="getBuyScoreType(item.buy_score) === 'success' ? '#10b981' : (getBuyScoreType(item.buy_score) === 'warning' ? '#f59e0b' : '#ef4444')"
                >
                  <template #default="{ percentage }">
                    <span class="mini-score">{{ percentage }}</span>
                  </template>
                </el-progress>
              </div>
            </div>
          </div>
        </div>

        <!-- 行为按钮区 -->
        <div class="item-actions">
          <el-button type="primary" plain @click="viewDetail(item)">深度分析</el-button>
          <el-button type="success" plain @click="openPriceDialog(item.product_id)">录入价格</el-button>
          <el-button type="info" plain @click="$router.push(`/purchases?id=${item.product_id}`)">进货建议</el-button>
        </div>
      </div>

      <el-empty v-if="filteredPredictionList.length === 0" description="未搜索到匹配的预测数据" />
    </div>
    
    <!-- 详情对话框 -->
    <el-dialog 
      v-model="detailDialogVisible" 
      :title="`${selectedPrediction?.product_name || ''} - 趋势深度分析`" 
      width="950px"
      class="premium-dialog analysis-dialog"
      append-to-body
      destroy-on-close
    >
      <div v-loading="detailLoading" style="min-height: 400px">
        <template v-if="selectedPrediction">
          <!-- 核心统计大卡片 -->
          <div class="analysis-hero">
            <el-row :gutter="20">
              <el-col :span="16">
                 <!-- 图表区域 -->
                 <div class="chart-container">
                   <VChart v-if="chartOptions" :option="chartOptions" autoresize />
                   <el-empty v-else description="暂无历史趋势数据" :image-size="80" />
                 </div>
              </el-col>
              <el-col :span="8">
                <div class="stat-sidebar">
                  <div class="side-metric primary">
                    <div class="label">预测价 (估)</div>
                    <div class="value">
                      {{ selectedPrediction.predicted_price ? formatCurrency(selectedPrediction.predicted_price) : '计算中' }}
                    </div>
                    <div v-if="selectedPrediction.price_diff_percent != null" :class="['sub-value', getTrendClass(selectedPrediction.trend)]">
                      {{ selectedPrediction.price_diff_percent > 0 ? '+' : '' }}{{ selectedPrediction.price_diff_percent.toFixed(1) }}% 变动预期
                    </div>
                  </div>
                  
                  <div class="side-metric">
                    <div class="label">模型置信度</div>
                    <div class="value-row">
                      <el-progress 
                        type="circle" 
                        :percentage="selectedPrediction.confidence_score || 0" 
                        :width="60" 
                        :stroke-width="8"
                        :color="getTrendType(getConfidenceType(selectedPrediction.confidence_score)) === 'success' ? '#10b981' : '#f59e0b'"
                      />
                      <div class="confidence-text">
                        <span class="status-label">预测可靠度</span>
                        <span class="score">{{ selectedPrediction.confidence_score }}%</span>
                      </div>
                    </div>
                  </div>

                  <div class="side-metric">
                    <div class="label">进货准备度</div>
                    <div class="value-row">
                      <el-progress 
                        type="circle" 
                        :percentage="selectedPrediction.buy_score || 0" 
                        :width="60" 
                        :stroke-width="8"
                        :color="getBuyScoreType(selectedPrediction.buy_score) === 'success' ? '#10b981' : (getBuyScoreType(selectedPrediction.buy_score) === 'warning' ? '#f59e0b' : '#ef4444')"
                      />
                      <div class="confidence-text">
                        <span class="status-label">建议评分</span>
                        <span class="score">{{ selectedPrediction.buy_score }}</span>
                      </div>
                    </div>
                  </div>
                </div>
              </el-col>
            </el-row>
          </div>

          <!-- 分析标签 & 日均值 -->
          <div class="detail-tags premium">
            <div class="tag-item">
               <el-icon class="icon"><TrendCharts /></el-icon>
               <span class="label">当前趋势</span>
               <el-tag :type="getTrendType(selectedPrediction.trend)" size="small">
                 {{ getTrendLabel(selectedPrediction.trend) }}
               </el-tag>
            </div>
            <div class="tag-item">
               <el-icon class="icon"><Plus /></el-icon>
               <span class="label">日均动能</span>
               <span :class="['value-tag', selectedPrediction.daily_change_pct! > 0 ? 'up' : 'down']">
                 {{ (selectedPrediction.daily_change_pct || 0) > 0 ? '+' : '' }}{{ (selectedPrediction.daily_change_pct || 0).toFixed(2) }}%
               </span>
            </div>
            <div class="tag-item">
               <el-icon class="icon"><Refresh /></el-icon>
               <span class="label">数据样本</span>
               <span class="value-tag">{{ selectedPrediction.data_points }} 点</span>
            </div>
          </div>
          
          <!-- AI 智能分析建议 -->
          <div class="ai-insight-card" :class="selectedPrediction.trend">
             <div class="insight-header">
                <span class="ai-badge">AI INSIGHT</span>
                <span class="insight-title">进货与销售策略建议</span>
             </div>
             <p class="insight-content">{{ selectedPrediction.suggestion || '正在通过 AI 模型分析当前市场动能，请稍后...' }}</p>
          </div>
          
          <!-- 历史明细抽屉式区域 -->
          <el-collapse class="history-collapse">
            <el-collapse-item name="history">
              <template #title>
                <div class="collapse-title">
                  <el-icon><Refresh /></el-icon>
                  查看历史价格明细 ({{ selectedPrediction.history_prices?.length || 0 }} 条)
                </div>
              </template>
              <el-table 
                v-if="selectedPrediction.history_prices?.length" 
                :data="selectedPrediction.history_prices" 
                max-height="200" 
                size="small"
                stripe
              >
                <el-table-column prop="date" label="记录日期" />
                <el-table-column label="价格" align="right">
                  <template #default="{ row }">
                    <span class="price-val">{{ formatCurrency(row.price) }}</span>
                  </template>
                </el-table-column>
                <el-table-column label="涨跌情况" width="120" align="center">
                  <template #default="{ $index, row }">
                    <template v-if="$index < selectedPrediction.history_prices.length - 1">
                       <span v-if="row.price > selectedPrediction.history_prices[$index+1].price" class="trend-down">↓</span>
                       <span v-else-if="row.price < selectedPrediction.history_prices[$index+1].price" class="trend-up">↑</span>
                       <span v-else>-</span>
                    </template>
                    <span v-else>-</span>
                  </template>
                </el-table-column>
              </el-table>
            </el-collapse-item>
          </el-collapse>
        </template>
        
        <el-empty v-else-if="!detailLoading" description="未能加载到商品预测详情，这可能是因为数据量极度匮乏。" />
      </div>
      
      <template #footer>
        <div class="footer-actions">
           <el-button @click="detailDialogVisible = false">暂时离开</el-button>
           <el-button type="primary" size="large" @click="openPriceDialog(selectedPrediction?.product_id)">
             <el-icon><Plus /></el-icon> 录入新价格补齐数据
           </el-button>
        </div>
      </template>
    </el-dialog>
    
    <!-- 批量添加价格对话框 -->
    <el-dialog 
      v-model="priceDialogVisible" 
      title="批量添加价格记录" 
      width="900px"
      :close-on-click-modal="false"
      append-to-body
      destroy-on-close
    >
      <div class="batch-form">
        <!-- 公共字段 -->
        <div class="common-fields">
          <el-row :gutter="20">
            <el-col :span="8">
              <el-form-item label="日期" required style="margin-bottom: 0">
                <el-input 
                  v-model="batchForm.record_date" 
                  type="date"
                  style="width: 100%"
                />
              </el-form-item>
            </el-col>
            <el-col :span="16">
              <el-form-item label="备注" style="margin-bottom: 0">
                <el-input v-model="batchForm.note" placeholder="统一备注（可选）" />
              </el-form-item>
            </el-col>
          </el-row>
        </div>

        <div class="form-header">
          <el-button type="primary" link @click="addPriceItem">
            <el-icon><Plus /></el-icon> 添加一行
          </el-button>
        </div>
        
        <el-table :data="priceItems" border>
          <el-table-column label="#" width="50" align="center">
            <template #default="{ $index }">{{ $index + 1 }}</template>
          </el-table-column>
          
          <el-table-column label="商品" min-width="200">
            <template #default="{ row }">
              <el-select 
                v-model="row.product_id" 
                filterable 
                :filter-method="handleFormFilter"
                placeholder="搜索名称/编号/别名" 
                style="width: 100%"
                @change="onProductSelect(row)"
                @visible-change="handleFormVisibleChange"
              >
                <el-option
                  v-for="p in formFilteredProducts"
                  :key="p.id"
                  :label="getFormProductLabel(p)"
                  :value="p.id"
                />
              </el-select>
            </template>
          </el-table-column>
          
          <el-table-column label="价格 (¥)" width="140">
            <template #default="{ row }">
              <el-input-number 
                v-model="row.price" 
                :min="0.01" 
                :precision="2" 
                :controls="false"
                style="width: 100%" 
                placeholder="0.00"
              />
            </template>
          </el-table-column>
          
          <el-table-column label="" width="60" align="center">
            <template #default="{ $index }">
              <el-button 
                type="danger" 
                link 
                :disabled="priceItems.length <= 1"
                @click="removePriceItem($index)"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
      
      <template #footer>
        <el-button @click="priceDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handlePriceSubmit">确认添加</el-button>
      </template>
    </el-dialog>

    <!-- 导入预览对话框 -->
    <el-dialog v-model="importPreviewVisible" title="导入预览" width="850px" append-to-body destroy-on-close>
      <el-alert
        v-if="importResults.errors.length"
        title="解析过程中发现了一些列错误或格式问题，详见下方提示。"
        type="error"
        show-icon
        style="margin-bottom: 16px"
      />

      <el-tabs v-model="importActiveTab">
        <el-tab-pane :label="`系统中存在的商品 (${importResults.existing.length})`" name="existing">
          <el-table :data="importResults.existing" max-height="400" border stripe>
            <el-table-column prop="row" label="行号" width="70" align="center" />
            <el-table-column prop="product_code" label="商品编号" width="120" />
            <el-table-column prop="product_name" label="系统名称" min-width="150" />
            <el-table-column prop="raw_name" label="文件原始名称" min-width="150" />
            <el-table-column label="价格" width="120" align="right">
              <template #default="{ row }">
                <span class="text-bold">{{ formatCurrency(row.price) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="record_date" label="记录日期" width="110" />
          </el-table>
        </el-tab-pane>

        <el-tab-pane :label="`系统中找不到的商品 (${importResults.missing.length})`" name="missing">
          <el-alert
            title="以下名称无法在系统中匹配到对应的商品，请检查名称是否完全一致（或检查别名），或者先在商品管理中创建它们。"
            type="warning"
            :closable="false"
            style="margin-bottom: 12px"
          />
          <el-table :data="importResults.missing" max-height="400" border>
            <el-table-column prop="row" label="行号" width="70" align="center" />
            <el-table-column prop="raw_name" label="文件原始名称" min-width="200" />
            <el-table-column prop="price" label="原始价格" width="120" align="right">
              <template #default="{ row }">
                {{ formatCurrency(row.price) }}
              </template>
            </el-table-column>
            <el-table-column label="操作/状态" width="220" align="center">
              <template #default="{ row, $index }">
                <el-select
                  v-model="row.manual_id"
                  placeholder="手动选择商品进行匹配"
                  filterable
                  clearable
                  :filter-method="handleFormFilter"
                  style="width: 100%"
                  @change="(val: number) => confirmManualMatch(val, row, $index)"
                  @visible-change="handleFormVisibleChange"
                  size="small"
                >
                  <el-option
                    v-for="p in formFilteredProducts"
                    :key="p.id"
                    :label="getFormProductLabel(p)"
                    :value="p.id"
                  />
                  <template #empty>
                    <div style="padding: 10px; text-align: center; color: #999">
                      未找到匹配商品
                    </div>
                  </template>
                </el-select>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane v-if="importResults.errors.length" label="格式错误" name="errors">
          <div class="error-list">
            <div v-for="(err, idx) in importResults.errors" :key="idx" class="error-item">
              {{ err }}
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="importPreviewVisible = false">取消</el-button>
          <el-button 
            type="primary" 
            :disabled="importResults.existing.length === 0" 
            @click="startBatchImport"
          >
            去导入存在的商品 ({{ importResults.existing.length }})
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.search-card {
  margin-bottom: 16px;
}
.text-gray {
  color: #999;
}

.mini-score {
  font-size: 11px;
  font-weight: 800;
  color: #1a1a1a;
}

.buy-score-box {
  display: flex;
  justify-content: center;
  margin-top: -4px;
}

.trend-up {
  color: var(--success-color);
}

.trend-down {
  color: var(--danger-color);
}

.trend-stable {
  color: #8c8c8c;
}

/* 趋势深度分析 Premium Dialog */
.premium-dialog :deep(.el-dialog) {
  border-radius: 24px;
  overflow: hidden;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
}

.analysis-hero {
  background: white;
  border-radius: 20px;
  padding: 12px;
  margin-bottom: 24px;
}

.analysis-dialog :deep(.el-dialog__body) {
  padding: 24px 32px;
  position: relative;
}

.analysis-dialog :deep(.el-dialog__body)::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 6px;
  background: linear-gradient(to bottom, #8b5cf6, #d946ef);
}

.chart-container {
  height: 360px;
  width: 100%;
}

.stat-sidebar {
  display: flex;
  flex-direction: column;
  gap: 20px;
  height: 100%;
}

.side-metric {
  background: white;
  padding: 24px;
  border-radius: 20px;
  border: 1px solid #f1f5f9;
  transition: all 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
}

.side-metric:not(.primary):hover {
  transform: translateY(-5px);
  box-shadow: 0 12px 24px rgba(0, 0, 0, 0.04);
  border-color: #e2e8f0;
}

.confidence-text .score {
  font-size: 24px;
  font-weight: 900;
  color: #1e293b;
  letter-spacing: -0.5px;
}

.side-metric.primary {
  background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
  color: white;
  box-shadow: 0 12px 30px rgba(99, 102, 241, 0.3);
  padding: 24px;
}

.side-metric .label {
  font-size: 13px;
  margin-bottom: 8px;
  opacity: 0.8;
}

.side-metric .value {
  font-size: 24px;
  font-weight: 800;
  letter-spacing: -0.5px;
}

.side-metric .sub-value {
  font-size: 13px;
  margin-top: 8px;
  background: rgba(255, 255, 255, 0.25);
  backdrop-filter: blur(4px);
  padding: 4px 12px;
  border-radius: 12px;
  display: inline-block;
  font-weight: 700;
}

.side-metric .value-row {
  display: flex;
  align-items: center;
  gap: 16px;
}

.confidence-text {
  display: flex;
  flex-direction: column;
}

.confidence-text .status-label {
  font-size: 12px;
  color: #64748b;
}

.confidence-text .score {
  font-size: 18px;
  font-weight: 700;
  color: #1e293b;
}

.detail-tags.premium {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  background: #f1f5f9;
  padding: 12px;
  border-radius: 16px;
  margin: 20px 0;
}

.tag-item {
  display: flex;
  align-items: center;
  gap: 8px;
  background: white;
  padding: 10px 16px;
  border-radius: 12px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.02);
}

.tag-item .icon {
  color: #6366f1;
  font-size: 18px;
}

.tag-item .label {
  font-size: 13px;
  color: #64748b;
  flex: 1;
}

.tag-item .value-tag {
  font-weight: 700;
  font-size: 14px;
}

.value-tag.up { color: #10b981; }
.value-tag.down { color: #ef4444; }

.ai-insight-card {
  padding: 20px;
  border-radius: 16px;
  margin-bottom: 24px;
  border-left: 6px solid #6366f1;
  background: #eef2ff;
}

.ai-insight-card.up { border-left-color: #10b981; background: #ecfdf5; }
.ai-insight-card.down { border-left-color: #ef4444; background: #fef2f2; }

.insight-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}

.ai-badge {
  background: #6366f1;
  color: white;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 900;
  letter-spacing: 1px;
}

.up .ai-badge { background: #10b981; }
.down .ai-badge { background: #ef4444; }

.insight-title {
  font-size: 15px;
  font-weight: 700;
  color: #1e293b;
}

.insight-content {
  font-size: 14px;
  line-height: 1.6;
  color: #475569;
  margin: 0;
}

.history-collapse {
  border: none;
  background: transparent;
}

.history-collapse :deep(.el-collapse-item__header) {
  border-radius: 12px;
  padding: 0 16px;
  background: #f8fafc;
  border: 1px solid #f1f5f9;
}

.collapse-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  color: #475569;
}

.price-val {
  font-weight: 700;
  font-family: monospace;
}

.footer-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  width: 100%;
}

/* 批量表单 */
.batch-form {
  padding: 0 4px;
}

.common-fields {
  margin-bottom: 20px;
  padding: 16px;
  background: #f5f7fa;
  border-radius: 4px;
  border: 1px solid var(--border-color);
}

.form-header {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 12px;
}
</style>

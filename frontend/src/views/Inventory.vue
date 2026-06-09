<script setup lang="ts">
import { ref, reactive, onMounted, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { inventoryApi, productApi, purchaseApi, recycleApi } from '@/api'
import { useStoreStore } from '@/stores/store'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart, BarChart } from 'echarts/charts'
import {
  TitleComponent,
  TooltipComponent,
  GridComponent,
  LegendComponent
} from 'echarts/components'

use([
  CanvasRenderer,
  LineChart,
  BarChart,
  TitleComponent,
  TooltipComponent,
  GridComponent,
  LegendComponent
])

const storeStore = useStoreStore()
import { useProductFilter } from '@/composables/use-product-filter'
import { EditPen, Clock, Goods, TrendCharts, Wallet, Search, Refresh, DataAnalysis } from '@element-plus/icons-vue'

interface InventoryItem {
  product_id: number
  product_code: string
  product_name: string
  category_name?: string
  stock_quantity: number
  stock_value: number
  market_price: number
  market_value: number
  predicted_price: number
  predicted_value: number
  stock_profit: number
  selling_price: number
  store_selling_price?: number | null
}

const loading = ref(false)
const inventoryList = ref<InventoryItem[]>([])
const total = ref(0)
const products = ref<any[]>([])
const totalStockValue = ref(0) // 总库存价值 (成本)
const totalMarketValue = ref(0) // 总库存市值
const totalPredictedValue = ref(0) // 总库存预测价值
const totalCurrentProfit = ref(0) // 当前库存总估盈亏
const totalQuantity = ref(0) // 总库存数量
const skuCount = ref(0) // 有库存品种数

// 商品搜索过滤
const { filteredProducts, handleFilter, handleVisibleChange, getProductLabel } = useProductFilter(products)

// 查询参数
const queryParams = reactive({
  page: 1,
  page_size: 20,
  search: ''
})

function handleSearch() {
  queryParams.page = 1
  loadInventory()
}

// 调整对话框
const adjustDialogVisible = ref(false)
const adjustForm = reactive({
  product_id: undefined as number | undefined,
  adjust_type: 'add' as 'add' | 'subtract' | 'set',
  quantity: undefined as number | undefined,
  price: undefined as number | undefined,
  reason: '',
  note: ''
})

// 报表对话框
const reportDialogVisible = ref(false)
const reportLoading = ref(false)
const currentReportProduct = ref<any>(null)
const reportDays = ref(30)
const reportStats = ref<any>(null)
const reportPurchases = ref<any[]>([])
const reportRecycles = ref<any[]>([])
const reportTab = ref('summary')
const reportDateRange = ref<[Date, Date] | null>(null)

// 调整历史对话框
const historyDialogVisible = ref(false)
const adjustHistory = ref<any[]>([])

// 调整原因选项
const reasonOptionsMap: Record<string, string[]> = {
  add: ['进货', '盘盈', '赠送', '其他'],
  subtract: ['销售', '盘亏', '损耗', '其他'],
  set: ['盘点校准', '其他']
}

const currentReasonOptions = computed(() => {
  return reasonOptionsMap[adjustForm.adjust_type] || []
})

// 监听调整类型变化，重置原因
watch(() => adjustForm.adjust_type, () => {
  adjustForm.reason = ''
  adjustForm.price = undefined
})

onMounted(() => {
  loadInventory()
  loadProducts()
  loadOverview()
})

watch(() => storeStore.currentStoreId, () => {
  loadInventory()
  loadProducts()
  loadOverview()
})

async function loadInventory() {
  loading.value = true
  try {
    const params = { ...queryParams, store_id: storeStore.currentStoreId }
    const res: any = await inventoryApi.getList(params)
    inventoryList.value = res.items || []
    total.value = res.total || 0
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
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

async function loadOverview() {
  try {
    const res: any = await inventoryApi.getOverview({ store_id: storeStore.currentStoreId })
    totalStockValue.value = res.total_stock_value || 0
    totalMarketValue.value = res.total_market_value || 0
    totalPredictedValue.value = res.total_predicted_value || 0
    totalCurrentProfit.value = res.total_current_profit || 0
    totalQuantity.value = res.total_quantity || 0
    skuCount.value = res.sku_count || 0
  } catch (error) {
    console.error(error)
  }
}

function handlePageChange(page: number) {
  queryParams.page = page
  loadInventory()
}

function openAdjustDialog(item?: InventoryItem) {
  Object.assign(adjustForm, {
    product_id: item?.product_id || undefined,
    adjust_type: 'add',
    quantity: undefined,
    price: undefined,
    reason: '',
    note: ''
  })
  adjustDialogVisible.value = true
}

async function handleAdjustSubmit() {
  if (!adjustForm.product_id || adjustForm.quantity === undefined || !adjustForm.reason) {
    ElMessage.warning('请填写完整信息')
    return
  }
  
  try {
    await inventoryApi.adjust({
      product_id: adjustForm.product_id,
      adjust_type: adjustForm.adjust_type,
      quantity: adjustForm.quantity,
      price: adjustForm.price,
      reason: adjustForm.reason,
      store_id: storeStore.currentStoreId,
      note: adjustForm.note
    })
    ElMessage.success('库存调整成功')
    adjustDialogVisible.value = false
    loadInventory()
    loadOverview() // 刷新总价值
  } catch (error) {
    // 错误已处理
  }
}

async function openHistoryDialog() {
  try {
    const res: any = await inventoryApi.getAdjustHistory({ page_size: 50, store_id: storeStore.currentStoreId })
    adjustHistory.value = res.items || []
    historyDialogVisible.value = true
  } catch (error) {
    console.error(error)
  }
}

async function openReportDialog(item: InventoryItem) {
  currentReportProduct.value = item
  reportStats.value = null
  reportPurchases.value = []
  reportRecycles.value = []
  reportDialogVisible.value = true
  reportTab.value = 'summary'
  fetchReportData()
}

async function fetchReportData() {
  if (!currentReportProduct.value) return
  reportLoading.value = true
  try {
    const pid = currentReportProduct.value.product_id
    const params: any = { store_id: storeStore.currentStoreId }
    
    if (reportDateRange.value && reportDateRange.value.length === 2) {
      params.start_date = reportDateRange.value[0].toISOString()
      params.end_date = reportDateRange.value[1].toISOString()
    } else {
      params.days = reportDays.value
    }
    
    // 并发获取统计、进货历史、回收历史
    const [stats, purchases, recycles]: any = await Promise.all([
      inventoryApi.getStats(pid, params),
      purchaseApi.getList({ product_id: pid, ...params, page_size: 50 }),
      recycleApi.getList({ product_id: pid, ...params, page_size: 50 })
    ])
    
    reportStats.value = stats
    reportPurchases.value = purchases.items || []
    reportRecycles.value = recycles.items || []
  } catch (error) {
    console.error('加载报表失败:', error)
  } finally {
    reportLoading.value = false
  }
}

const chartOption = computed(() => {
  if (!reportStats.value || !reportStats.value.daily) return {}
  
  const daily = reportStats.value.daily
  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(255, 255, 255, 0.9)',
      borderWidth: 0,
      padding: 12,
      boxShadow: '0 4px 12px rgba(0,0,0,0.1)',
      formatter: (params: any[]) => {
        let res = `<div style="font-weight:600;margin-bottom:8px;">${params[0].axisValue}</div>`
        params.forEach(p => {
          const val = typeof p.value === 'number' ? p.value.toLocaleString() : p.value
          const marker = p.marker
          res += `<div style="display:flex;justify-content:space-between;gap:20px;margin-bottom:4px;">
                    <span>${marker} ${p.seriesName}</span>
                    <span style="font-weight:600;">${val}</span>
                  </div>`
        })
        return res
      }
    },
    legend: {
      data: ['回收利润', '7日趋势', '回收数量', '均价'],
      bottom: 0,
      icon: 'circle'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '12%',
      top: '15%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: daily.map((d: any) => d.date.split('-').slice(1).join('/')),
      axisLine: { lineStyle: { color: '#E5E7EB' } },
      axisLabel: { color: '#6B7280', rotate: 30 }
    },
    yAxis: [
      {
        type: 'value',
        name: '利润 (¥)',
        splitLine: { lineStyle: { type: 'dashed', color: '#F3F4F6' } }
      },
      {
        type: 'value',
        name: '数量/价格',
        position: 'right',
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: '回收利润',
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        data: daily.map((d: any) => d.profit),
        itemStyle: { color: '#10B981' },
        lineStyle: { width: 3 }
      },
      {
        name: '7日趋势',
        type: 'line',
        smooth: true,
        symbol: 'none',
        data: daily.map((d: any) => d.ma7_profit),
        itemStyle: { color: '#059669' },
        lineStyle: { width: 2, type: 'dashed', opacity: 0.6 }
      },
      {
        name: '回收数量',
        type: 'bar',
        yAxisIndex: 1,
        barWidth: '40%',
        data: daily.map((d: any) => d.qty),
        itemStyle: { color: '#6366F1', opacity: 0.3 }
      },
      {
        name: '均价',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        symbol: 'none',
        data: daily.map((d: any) => d.avg_price),
        itemStyle: { color: '#F59E0B' },
        lineStyle: { width: 1.5, opacity: 0.8 }
      }
    ]
  }
})

function formatCurrency(num: number): string {
  return `¥${num.toLocaleString('zh-CN', { minimumFractionDigits: 2 })}`
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleString('zh-CN')
}

function getAdjustTypeLabel(type: string): string {
  const map: Record<string, string> = {
    add: '增加',
    subtract: '减少',
    set: '设置为'
  }
  return map[type] || type
}
</script>

<template>
  <div class="inventory-page">
    <div class="page-header">
      <h1>库存查询</h1>
    </div>

    <!-- 顶栏统计: 使用高级分析卡片 -->
    <el-row :gutter="20" class="stat-row">
      <el-col :xs="24" :sm="12" :lg="8">
        <div class="stat-card">
          <div class="stat-badge" style="background: rgba(99, 102, 241, 0.1); color: #6366f1;">
            <el-icon :size="24"><Goods /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-value">{{ skuCount }}</div>
            <div class="stat-label">有库存品种数</div>
          </div>
          <div class="stat-divider"></div>
          <div class="stat-content">
            <div class="stat-value">{{ totalQuantity }}</div>
            <div class="stat-label">总库存件数</div>
          </div>
        </div>
      </el-col>
      
      <el-col :xs="24" :sm="12" :lg="8">
        <div class="stat-card">
          <div class="stat-badge" style="background: rgba(245, 158, 11, 0.1); color: #f59e0b;">
            <el-icon :size="24"><TrendCharts /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-value">{{ formatCurrency(totalMarketValue) }}</div>
            <div class="stat-label">总库存当前市值</div>
          </div>
          <div class="stat-divider"></div>
          <div class="stat-content">
            <div class="stat-value warning">{{ formatCurrency(totalPredictedValue) }}</div>
            <div class="stat-label">总库存预测价值</div>
          </div>
        </div>
      </el-col>

      <el-col :xs="24" :sm="12" :lg="8">
        <div class="stat-card">
          <div class="stat-badge" :style="{ background: totalCurrentProfit >=0 ? 'rgba(16, 185, 129, 0.1)' : 'rgba(239, 68, 68, 0.1)', color: totalCurrentProfit >= 0 ? '#10b981' : '#ef4444' }">
            <el-icon :size="24"><Wallet /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-value">{{ formatCurrency(totalStockValue) }}</div>
            <div class="stat-label">总库存进价成本</div>
          </div>
          <div class="stat-divider"></div>
          <div class="stat-content">
            <div :class="['stat-value', totalCurrentProfit >= 0 ? 'up' : 'down']">
              {{ formatCurrency(totalCurrentProfit) }}
              <span :class="['trend-tag', totalCurrentProfit >= 0 ? 'trend-up' : 'trend-down']">
                {{ ((totalCurrentProfit / Math.max(totalStockValue, 1)) * 100).toFixed(1) }}%
              </span>
            </div>
            <div class="stat-label">当前总估盈亏</div>
          </div>
        </div>
      </el-col>
    </el-row>

    <!-- 搜索筛选栏 -->
    <el-card class="search-card" shadow="never">
      <el-form :inline="true" @submit.prevent="handleSearch" class="compact-form">
        <el-form-item>
          <el-input
            v-model="queryParams.search"
            placeholder="搜索商品名称 / 编号 / 别名"
            clearable
            :prefix-icon="Search"
            style="width: 320px"
            @clear="handleSearch"
            @keyup.enter="handleSearch"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
          <el-button :icon="Refresh" @click="() => { queryParams.search = ''; handleSearch(); }">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 操作栏 -->
    <div class="table-actions">
      <el-button type="primary" @click="openAdjustDialog()">
        <el-icon><EditPen /></el-icon> 手动调整库存
      </el-button>
      <el-button @click="openHistoryDialog">
        <el-icon><Clock /></el-icon> 调整历史
      </el-button>
    </div>
    
    <!-- 库存列表: 使用 Rich Card List 样式 -->
    <div class="rich-list-container" v-loading="loading">
      <div v-for="item in inventoryList" :key="item.product_id" class="rich-list-item">
        <!-- 库存状态指示条 -->
        <div :class="['status-strip', item.stock_quantity > 10 ? 'success' : item.stock_quantity > 0 ? 'warning' : 'danger']"></div>

        <div class="item-main-info">
          <div class="item-header">
            <span class="item-title">{{ item.product_name }}</span>
            <el-tag v-if="item.category_name" type="info" size="small">{{ item.category_name }}</el-tag>
          </div>

          <div class="item-meta">
            <span>编号: <strong>{{ item.product_code }}</strong></span>
            <span>当前单价: <strong>{{ formatCurrency(item.market_price) }}</strong></span>
            <span>参考售价: <strong class="success">{{ formatCurrency(item.store_selling_price || item.selling_price) }}</strong></span>
            <span class="ml-4">预测价格: <strong class="warning">{{ formatCurrency(item.predicted_price) }}</strong></span>
          </div>

          <!-- 库存数据面板 -->
          <div class="metric-section">
            <div class="metric-item">
              <span class="metric-label">库存数量</span>
              <span :class="['metric-value', item.stock_quantity <= 5 ? 'trend-down' : '']">
                {{ item.stock_quantity }}
              </span>
            </div>
            <div class="metric-item">
              <span class="metric-label">成本价值</span>
              <span class="metric-value">¥{{ item.stock_value.toLocaleString() }}</span>
            </div>
            <div class="metric-item">
              <span class="metric-label">当前库存市值</span>
              <span class="metric-value highlight primary">
                 ¥{{ item.market_value.toLocaleString() }}
              </span>
            </div>
            <div class="metric-item">
              <span class="metric-label">预测价值</span>
              <span class="metric-value highlight warning">
                 ¥{{ item.predicted_value.toLocaleString() }}
              </span>
            </div>
            <div class="metric-item">
              <span class="metric-label">当前估盈亏</span>
              <span :class="['metric-value', item.stock_profit >= 0 ? 'trend-up' : 'trend-down']">
                 {{ item.stock_profit >= 0 ? '+' : '' }}¥{{ item.stock_profit.toLocaleString() }}
              </span>
            </div>
            <div class="metric-item">
              <span class="metric-label">预估增值率</span>
              <span class="metric-value trend-up">
                +{{ ((item.market_value - item.stock_value) / Math.max(item.stock_value, 1) * 100).toFixed(1) }}%
              </span>
            </div>
          </div>
        </div>

        <!-- 操作区 -->
        <div class="item-actions">
          <el-button type="primary" plain @click="openAdjustDialog(item)">手动调整</el-button>
          <el-button type="info" plain @click="$router.push(`/prediction?id=${item.product_id}`)">价格趋势</el-button>
          <el-button type="success" plain @click="openReportDialog(item)">
            <el-icon><DataAnalysis /></el-icon> 数据报表
          </el-button>
        </div>
      </div>

      <el-empty v-if="inventoryList.length === 0" description="库存中暂无记录" />
    </div>

    <el-pagination
      v-model:current-page="queryParams.page"
      :page-size="queryParams.page_size"
      :total="total"
      layout="total, prev, pager, next"
      @current-change="handlePageChange"
      style="margin-top: 32px; justify-content: center;"
    />
    
    <!-- 库存调整对话框 -->
    <el-dialog v-model="adjustDialogVisible" title="手动调整库存" width="500px" append-to-body destroy-on-close>
      <el-form :model="adjustForm" label-width="80px">
        <el-form-item label="商品" required>
          <el-select 
            v-model="adjustForm.product_id" 
            filterable 
            :filter-method="handleFilter"
            placeholder="搜索名称/编号/别名" 
            style="width: 100%"
            @visible-change="handleVisibleChange"
          >
            <el-option
              v-for="p in filteredProducts"
              :key="p.id"
              :label="getProductLabel(p, `当前:${p.stock_quantity}`)"
              :value="p.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="调整类型" required>
          <el-radio-group v-model="adjustForm.adjust_type">
            <el-radio value="add">增加</el-radio>
            <el-radio value="subtract">减少</el-radio>
            <el-radio value="set">设置为</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="数量" required>
          <el-input-number v-model="adjustForm.quantity" :min="0" :precision="0" style="width: 100%" />
        </el-form-item>
        <el-form-item label="原因" required>
          <el-select v-model="adjustForm.reason" placeholder="请选择原因" style="width: 100%">
            <el-option v-for="r in currentReasonOptions" :key="r" :label="r" :value="r" />
          </el-select>
        </el-form-item>
        <el-form-item 
          v-if="(adjustForm.adjust_type === 'add' && adjustForm.reason === '进货') || (adjustForm.adjust_type === 'subtract' && adjustForm.reason === '销售')"
          :label="adjustForm.reason === '进货' ? '进货价' : '销售价'" 
          required
        >
          <el-input-number v-model="adjustForm.price" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="adjustForm.note" type="textarea" placeholder="可选备注" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="adjustDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleAdjustSubmit">确定</el-button>
      </template>
    </el-dialog>
    
    <!-- 调整历史对话框 -->
    <el-dialog v-model="historyDialogVisible" title="库存调整历史" width="800px" append-to-body destroy-on-close>
      <el-table :data="adjustHistory" max-height="400">
        <el-table-column prop="product_id" label="商品ID" width="80" />
        <el-table-column label="调整类型" width="100">
          <template #default="{ row }">
            {{ getAdjustTypeLabel(row.adjust_type) }}
          </template>
        </el-table-column>
        <el-table-column prop="quantity" label="数量" width="80" align="center" />
        <el-table-column prop="reason" label="原因" width="100" />
        <el-table-column prop="operator" label="操作人" width="100" />
        <el-table-column label="时间" width="170">
          <template #default="{ row }">
            {{ formatDate(row.create_time) }}
          </template>
        </el-table-column>
        <el-table-column prop="note" label="备注" min-width="120" />
      </el-table>
    </el-dialog>
    
    <!-- 商品数据报表对话框 -->
    <el-dialog 
      v-model="reportDialogVisible" 
      :title="`商品报表 - ${currentReportProduct?.product_name || ''}`" 
      width="1000px"
      top="5vh"
      append-to-body
      destroy-on-close
    >
      <div v-loading="reportLoading" class="report-content">
        <!-- 报表顶栏: 时间选择 -->
        <div class="report-header">
          <div class="flex items-center gap-4">
            <el-radio-group v-model="reportDays" @change="() => { reportDateRange = null; fetchReportData(); }" size="small">
              <el-radio-button :value="30">最近30天</el-radio-button>
              <el-radio-button :value="90">最近90天</el-radio-button>
              <el-radio-button :value="180">最近180天</el-radio-button>
              <el-radio-button :value="365">最近1年</el-radio-button>
            </el-radio-group>
            
            <el-date-picker
              v-model="reportDateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              size="small"
              style="width: 240px"
              @change="fetchReportData"
            />
          </div>
          
          <div class="report-meta">
            <span>编号: {{ currentReportProduct?.product_code }}</span>
            <el-divider direction="vertical" />
            <span>分类: {{ currentReportProduct?.category_name || '未分类' }}</span>
          </div>
        </div>

        <el-tabs v-model="reportTab">
          <el-tab-pane label="表现分析" name="summary">
            <!-- 统计卡片 -->
            <el-row :gutter="20" class="mini-stat-row">
              <el-col :span="6">
                <div class="mini-stat-card purchase">
                  <div class="label">累计进货</div>
                  <div class="value">{{ reportStats?.summary?.purchase_qty || 0 }} <small>件</small></div>
                  <div class="sub">均价 ¥{{ reportStats?.summary?.purchase_avg_price?.toFixed(2) || '0.00' }}</div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="mini-stat-card recycle">
                  <div class="label">累计回收</div>
                  <div class="value">{{ reportStats?.summary?.recycle_qty || 0 }} <small>件</small></div>
                  <div class="sub">均价 ¥{{ reportStats?.summary?.recycle_avg_price?.toFixed(2) || '0.00' }}</div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="mini-stat-card profit">
                  <div class="label">累计回收利润</div>
                  <div class="value">¥{{ reportStats?.summary?.recycle_profit?.toLocaleString() || 0 }}</div>
                  <div class="sub">峰值 ¥{{ reportStats?.summary?.max_daily_profit?.toLocaleString() || 0 }}/日</div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="mini-stat-card amount">
                  <div class="label">累计回收金额</div>
                  <div class="value">¥{{ reportStats?.summary?.recycle_amount?.toLocaleString() || 0 }}</div>
                  <div class="sub">收益率 {{ ((reportStats?.summary?.recycle_profit / Math.max(reportStats?.summary?.recycle_amount - reportStats?.summary?.recycle_profit || 0, 1)) * 100).toFixed(1) }}%</div>
                </div>
              </el-col>
            </el-row>

            <!-- 利润趋势图 -->
            <div class="chart-container" v-if="reportStats?.daily?.length > 0">
              <div class="chart-title">利润与回收量趋势</div>
              <v-chart class="performance-chart" :option="chartOption" autoresize />
            </div>
            <el-empty v-else description="暂无图表数据" :image-size="60" />
          </el-tab-pane>

          <el-tab-pane label="进货记录" name="purchases">
            <el-table :data="reportPurchases" height="400" stripe>
              <el-table-column prop="purchase_date" label="进货时间" width="160">
                <template #default="{ row }">{{ formatDate(row.purchase_date) }}</template>
              </el-table-column>
              <el-table-column prop="purchase_price" label="进货价" width="100" align="right">
                <template #default="{ row }">{{ formatCurrency(row.purchase_price) }}</template>
              </el-table-column>
              <el-table-column prop="quantity" label="数量" width="80" align="center" />
              <el-table-column label="总金额" width="120" align="right">
                <template #default="{ row }">{{ formatCurrency(row.purchase_price * row.quantity) }}</template>
              </el-table-column>
              <el-table-column prop="remaining_quantity" label="剩余" width="80" align="center" />
              <el-table-column prop="note" label="备注" min-width="120" show-overflow-tooltip />
            </el-table>
          </el-tab-pane>

          <el-tab-pane label="回收记录" name="recycles">
            <el-table :data="reportRecycles" height="400" stripe>
              <el-table-column prop="recycle_date" label="回收时间" width="160">
                <template #default="{ row }">{{ formatDate(row.recycle_date) }}</template>
              </el-table-column>
              <el-table-column prop="recycle_price" label="回收价" width="100" align="right">
                <template #default="{ row }">{{ formatCurrency(row.recycle_price) }}</template>
              </el-table-column>
              <el-table-column prop="quantity" label="数量" width="80" align="center" />
              <el-table-column prop="cost_price" label="成本参考" width="100" align="right">
                <template #default="{ row }">{{ formatCurrency(row.cost_price) }}</template>
              </el-table-column>
              <el-table-column prop="actual_profit" label="实际利润" width="100" align="right">
                <template #default="{ row }">
                  <span :class="row.actual_profit >= 0 ? 'text-success' : 'text-danger'">
                    {{ row.actual_profit >= 0 ? '+' : '' }}{{ formatCurrency(row.actual_profit) }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="note" label="备注" min-width="120" show-overflow-tooltip />
            </el-table>
          </el-tab-pane>
        </el-tabs>
      </div>
    </el-dialog>
  </div>
</template>

<style scoped>
.report-content {
  padding: 10px 0;
}

.report-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.report-meta {
  font-size: 13px;
  color: #6b7280;
}

.mini-stat-row {
  margin-bottom: 24px;
}

.mini-stat-card {
  padding: 16px;
  border-radius: 12px;
  background: #f9fafb;
  border: 1px solid #f3f4f6;
}

.mini-stat-card .label {
  font-size: 12px;
  color: #6b7280;
  margin-bottom: 4px;
}

.mini-stat-card .value {
  font-size: 20px;
  font-weight: 600;
  color: #111827;
  margin-bottom: 2px;
}

.mini-stat-card .sub {
  font-size: 11px;
  color: #9ca3af;
}

.mini-stat-card.purchase { border-left: 4px solid #6366f1; }
.mini-stat-card.recycle { border-left: 4px solid #f59e0b; }
.mini-stat-card.profit { border-left: 4px solid #10b981; }
.mini-stat-card.amount { border-left: 4px solid #8b5cf6; }

.chart-container {
  background: #fff;
  border: 1px solid #f3f4f6;
  border-radius: 12px;
  padding: 20px;
  margin-top: 10px;
}

.chart-title {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 20px;
  color: #374151;
}

.performance-chart {
  height: 320px;
  width: 100%;
}

.text-success { color: #10b981; }
.text-danger { color: #ef4444; }

/* 页面样式 */
.stat-row {
  margin-bottom: 24px;
}

.stat-card {
  background: white;
  padding: 16px 10px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid rgba(0, 0, 0, 0.02);
  box-shadow: 0 10px 30px -10px rgba(0, 0, 0, 0.05);
  height: 100%;
}

.stat-divider {
  width: 1px;
  height: 40px;
  background: rgba(0, 0, 0, 0.05);
  flex-shrink: 0;
}

.stat-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 20px 40px -15px rgba(0, 0, 0, 0.1);
}

.stat-badge {
  width: 48px;
  height: 48px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-content {
  flex: 1;
  min-width: 0;
}

.stat-value {
  font-size: 16px;
  font-weight: 800;
  color: #1a1a1a;
  line-height: 1.2;
  margin-bottom: 4px;
  font-family: 'DM Sans', sans-serif;
  white-space: nowrap;
}

.stat-label {
  font-size: 11px;
  color: #64748b;
  display: flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}

.trend-tag {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 8px;
  font-weight: 600;
  display: inline-block;
  vertical-align: middle;
  margin-left: 2px;
}

.trend-up {
  background: rgba(16, 185, 129, 0.1);
  color: #10b981;
}

.trend-down {
  background: rgba(239, 68, 68, 0.1);
  color: #ef4444;
}

.stat-value.up { color: #10b981; }
.stat-value.down { color: #ef4444; }

.trend-stable {
  background: rgba(148, 163, 184, 0.1);
  color: #64748b;
}

.warning {
  color: #8b5cf6;
}

.highlight.warning {
  color: #8b5cf6;
  font-weight: 700;
}

.item-meta .ml-4 {
  margin-left: 16px;
}

.search-card {
  margin-bottom: 24px;
  border-radius: 16px;
  border: none;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.03);
}

.search-card :deep(.el-card__body) {
  padding: 20px 24px;
}

/* 报表工具栏工具类 */
.flex { display: flex; }
.items-center { align-items: center; }
.gap-4 { gap: 16px; }
.mb-6 { margin-bottom: 24px; }
</style>

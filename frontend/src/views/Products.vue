<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { productApi, categoryApi, purchaseApi, recycleApi } from '@/api'
import { useStoreStore } from '@/stores/store'
import { watch } from 'vue'
import * as XLSX from 'xlsx'
import { Plus, Refresh, Upload, Delete, Top, Bottom, Search, Check, Close, ArrowLeft, InfoFilled } from '@element-plus/icons-vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart, BarChart } from 'echarts/charts'
import {
  TitleComponent,
  TooltipComponent,
  GridComponent,
  DatasetComponent,
  TransformComponent,
  LegendComponent
} from 'echarts/components'

const storeStore = useStoreStore()
// router is used in template as $router, so local constant 'router' can be removed if not used in script

use([
  CanvasRenderer,
  LineChart,
  BarChart,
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
  category_id?: number
  category_name?: string
  status: number
  stock_quantity: number
  stock_value: number
  stock_value_current: number
  stock_value_predicted: number
  current_price?: number
  predicted_price?: number
  trend?: string
  confidence_score?: number
  daily_change_pct?: number
  selling_price?: number
  pack_code?: string
  pack_price?: number
  store_selling_price?: number
  description?: string
  create_time?: string
  update_time?: string
}

// 预览数据接口
interface PreviewRow {
  code: string
  name: string
  alias: string
  category: string
  isValid: boolean
  errorMsg?: string
}

// ========== 页面 Tab 切换 ==========
const activeTab = ref('products')

const loading = ref(false)
const products = ref<Product[]>([])
const total = ref(0)
const categories = ref<any[]>([])

// 查询参数
const queryParams = reactive({
  page: 1,
  page_size: 20,
  search: '',
  category_id: undefined as number | undefined,
  status: undefined as number | undefined
})

// 对话框
const dialogVisible = ref(false)
const dialogTitle = ref('新增商品')
const editingId = ref<number | null>(null)

const form = reactive({
  code: '',
  name: '',
  alias: '',
  category_id: undefined as number | undefined,
  selling_price: undefined as number | undefined,
  pack_code: '',
  pack_price: undefined as number | undefined,
  status: 1,
  description: ''
})

// Excel 导入
const importDialogVisible = ref(false)
const uploadRef = ref()
const importStep = ref<'upload' | 'preview'>('upload')
const previewData = ref<PreviewRow[]>([])
const importFile = ref<File | null>(null)
const importing = ref(false)

// 统计预览数据
const previewStats = computed(() => {
  const validCount = previewData.value.filter(r => r.isValid).length
  const errorCount = previewData.value.length - validCount
  return { total: previewData.value.length, valid: validCount, error: errorCount }
})

// ========== 数据报表 ==========
const reportDialogVisible = ref(false)
const reportLoading = ref(false)
const selectedProductForReport = ref<Product | null>(null)
const reportData = reactive({
  purchases: [] as any[],
  recycles: [] as any[],
  summary: null as any,
  daily: [] as any[]
})
const reportDays = ref(30)
const reportDateRange = ref<[Date, Date] | null>(null)

async function fetchReportData() {
  if (!selectedProductForReport.value) return
  reportLoading.value = true
  try {
    const params: any = { store_id: storeStore.currentStoreId }
    if (reportDateRange.value && reportDateRange.value.length === 2) {
      params.start_date = reportDateRange.value[0].toISOString()
      params.end_date = reportDateRange.value[1].toISOString()
    } else {
      params.days = reportDays.value
    }

    const [pRes, rRes, stats]: any = await Promise.all([
      purchaseApi.getOrders({ product_id: selectedProductForReport.value.id, ...params, page_size: 5 }),
      recycleApi.getOrders({ product_id: selectedProductForReport.value.id, ...params, page_size: 5 }),
      productApi.getStats(selectedProductForReport.value.id, params)
    ])
    reportData.purchases = pRes.items || []
    reportData.recycles = rRes.items || []
    reportData.summary = stats.summary
    reportData.daily = stats.daily
  } catch (e) {
    console.error(e)
    ElMessage.error('查询报表数据失败')
  } finally {
    reportLoading.value = false
  }
}

async function openReport(product: Product) {
  selectedProductForReport.value = product
  reportDays.value = 30
  reportDateRange.value = null
  reportData.purchases = []
  reportData.recycles = []
  reportData.summary = null
  reportData.daily = []
  reportDialogVisible.value = true
  fetchReportData()
}

// 图表配置
const reportChartOptions = computed(() => {
  if (!reportData.daily || reportData.daily.length === 0) return null
  
  const dates = reportData.daily.map((d: any) => d.date)
  const profits = reportData.daily.map((d: any) => d.profit)
  const quantities = reportData.daily.map((d: any) => d.qty)
  const prices = reportData.daily.map((d: any) => d.price)
  
  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(255, 255, 255, 0.9)',
      borderWidth: 0,
      textStyle: { color: '#333' },
      formatter: (params: any) => {
        let result = `<div style="padding: 4px 8px"><div style="color: #64748b; font-size: 12px; margin-bottom: 4px">${params[0].name}</div>`
        params.forEach((p: any) => {
          const val = (p.seriesName.includes('利润') || p.seriesName.includes('价格')) 
            ? `¥${(p.value ?? 0).toLocaleString()}` 
            : `${p.value ?? 0} 件`
          result += `<div style="display: flex; align-items: center; justify-content: space-between; gap: 20px">
            <span style="display: flex; align-items: center; gap: 6px">
              <span style="width: 8px; height: 8px; border-radius: 50%; background: ${p.color}"></span>
              <span style="color: #475569; font-size: 13px">${p.seriesName}</span>
            </span>
            <span style="font-weight: 700; color: #1e293b">${val}</span>
          </div>`
        })
        result += `</div>`
        return result
      }
    },
    legend: {
      data: ['行情价格', '回收利润', '回收数量'],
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
      data: dates,
      axisLine: { lineStyle: { color: '#e2e8f0' } },
      axisLabel: { color: '#64748b' }
    },
    yAxis: [
      {
        type: 'value',
        name: '金额 (¥)',
        splitLine: { lineStyle: { type: 'dashed', color: '#f1f5f9' } },
        axisLabel: { color: '#64748b' }
      },
      {
        type: 'value',
        name: '数量',
        splitLine: { show: false },
        axisLabel: { color: '#64748b' }
      }
    ],
    series: [
      {
        name: '行情价格',
        data: prices,
        type: 'line',
        smooth: true,
        symbol: 'emptyCircle',
        symbolSize: 6,
        itemStyle: { color: '#f59e0b' },
        lineStyle: { width: 3, type: 'dashed' },
        z: 10
      },
      {
        name: '回收利润',
        data: profits,
        type: 'line',
        smooth: true,
        itemStyle: { color: '#10b981' },
        lineStyle: { width: 3 },
        areaStyle: {
          color: {
            type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [{ offset: 0, color: '#10b98133' }, { offset: 1, color: '#10b98100' }]
          }
        }
      },
      {
        name: '回收数量',
        data: quantities,
        type: 'bar',
        yAxisIndex: 1,
        itemStyle: { color: '#6366f199' },
        barWidth: '30%'
      }
    ]
  }
})

// ========== 分类管理 ==========
interface Category {
  id: number
  name: string
  parent_id?: number
  description?: string
}

const categoryLoading = ref(false)
const categoryDialogVisible = ref(false)
const isCategoryEditing = ref(false)
const editingCategoryId = ref<number | null>(null)
const categoryForm = reactive({
  name: '',
  description: ''
})

onMounted(() => {
  loadProducts()
  loadCategories()
})

watch(() => storeStore.currentStoreId, () => {
  loadProducts()
  loadCategories()
})

async function loadProducts() {
  loading.value = true
  try {
    const params = { ...queryParams, store_id: storeStore.currentStoreId }
    const res: any = await productApi.getList(params)
    products.value = res.items || []
    total.value = res.total || 0
  } catch (error) {
    console.error(error)
  } finally {
    loading.value = false
  }
}

async function loadCategories() {
  categoryLoading.value = true
  try {
    const res: any = await categoryApi.getList({ store_id: storeStore.currentStoreId })
    categories.value = res || []
  } catch (error) {
    console.error(error)
  } finally {
    categoryLoading.value = false
  }
}

function handleSearch() {
  queryParams.page = 1
  loadProducts()
}

function handlePageChange(page: number) {
  queryParams.page = page
  loadProducts()
}

function openAddDialog() {
  dialogTitle.value = '新增商品'
  editingId.value = null
  Object.assign(form, { 
    code: '', 
    name: '', 
    alias: '', 
    category_id: undefined, 
    selling_price: undefined,
    pack_code: '',
    pack_price: undefined,
    status: 1,
    description: ''
  })
  dialogVisible.value = true
}

function openEditDialog(row: Product) {
  dialogTitle.value = '编辑商品'
  editingId.value = row.id
  Object.assign(form, {
    code: row.code,
    name: row.name,
    alias: row.alias || '',
    category_id: row.category_id,
    selling_price: row.selling_price,
    pack_code: row.pack_code || '',
    pack_price: row.pack_price,
    status: row.status,
    description: row.description || ''
  })
  dialogVisible.value = true
}

async function handleSubmit() {
  try {
    if (editingId.value) {
      await productApi.update(editingId.value, {
        name: form.name,
        alias: form.alias,
        category_id: form.category_id,
        selling_price: form.selling_price,
        pack_code: form.pack_code,
        pack_price: form.pack_price,
        status: form.status,
        description: form.description
      })
      ElMessage.success('更新成功')
    } else {
      await productApi.create(form, { store_id: storeStore.currentStoreId })
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    loadProducts()
  } catch (error) {
    // 错误已在拦截器处理
  }
}

async function handleDelete(row: Product) {
  try {
    await ElMessageBox.confirm(`确定要删除商品"${row.name}"吗？`, '提示', {
      type: 'warning'
    })
    await productApi.delete(row.id)
    ElMessage.success('操作成功')
    loadProducts()
  } catch (error) {
    // 取消或错误
  }
}

// ========== Excel 预览功能 ==========

function openImportDialog() {
  importStep.value = 'upload'
  previewData.value = []
  importFile.value = null
  importDialogVisible.value = true
}

function closeImportDialog() {
  importDialogVisible.value = false
  importStep.value = 'upload'
  previewData.value = []
  importFile.value = null
  if (uploadRef.value) {
    uploadRef.value.clearFiles()
  }
}

// 解析 Excel 文件并预览
async function handleFileChange(file: any) {
  const rawFile = file.raw as File
  if (!rawFile) return
  
  importFile.value = rawFile
  
  try {
    const data = await readExcelFile(rawFile)
    previewData.value = validatePreviewData(data)
    importStep.value = 'preview'
  } catch (error) {
    ElMessage.error('文件解析失败，请检查文件格式')
    console.error(error)
  }
}

// 读取 Excel 文件
function readExcelFile(file: File): Promise<any[]> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      try {
        const data = e.target?.result
        const workbook = XLSX.read(data, { type: 'binary' })
        const firstSheetName = workbook.SheetNames[0]
        const worksheet = workbook.Sheets[firstSheetName]
        const jsonData = XLSX.utils.sheet_to_json(worksheet, { header: 1 }) as any[][]
        
        // 跳过表头，解析数据
        const rows: any[] = []
        for (let i = 1; i < jsonData.length; i++) {
          const row = jsonData[i]
          if (row && row.length > 0 && (row[0] || row[1])) {
            rows.push({
              code: String(row[0] || '').trim(),
              name: String(row[1] || '').trim(),
              alias: String(row[2] || '').trim(),
              category: String(row[3] || '').trim()
            })
          }
        }
        resolve(rows)
      } catch (err) {
        reject(err)
      }
    }
    reader.onerror = reject
    reader.readAsBinaryString(file)
  })
}

// 验证预览数据
function validatePreviewData(data: any[]): PreviewRow[] {
  const existingCodes = new Set(products.value.map(p => p.code))
  const seenCodes = new Set<string>()
  
  return data.map(row => {
    const errors: string[] = []
    
    if (!row.code) {
      errors.push('编号不能为空')
    } else if (existingCodes.has(row.code)) {
      errors.push('编号已存在')
    } else if (seenCodes.has(row.code)) {
      errors.push('编号重复')
    } else {
      seenCodes.add(row.code)
    }
    
    if (!row.name) {
      errors.push('名称不能为空')
    }
    
    return {
      ...row,
      isValid: errors.length === 0,
      errorMsg: errors.join('; ')
    }
  })
}

// 返回上传步骤
function goBackToUpload() {
  importStep.value = 'upload'
  previewData.value = []
  importFile.value = null
  if (uploadRef.value) {
    uploadRef.value.clearFiles()
  }
}

// 确认导入
async function confirmImport() {
  if (!importFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  
  if (previewStats.value.valid === 0) {
    ElMessage.warning('没有可导入的有效数据')
    return
  }
  
  importing.value = true
  try {
    const res: any = await productApi.import(importFile.value, storeStore.currentStoreId)
    const successCount = res.success_count || 0
    const errors = res.errors || []
    
    if (successCount > 0 && errors.length === 0) {
      ElMessage.success(`成功导入 ${successCount} 条记录`)
    } else if (successCount > 0 && errors.length > 0) {
      ElMessage.warning(`成功导入 ${successCount} 条，${errors.length} 条失败`)
      // 显示错误详情
      console.warn('导入错误:', errors)
    } else if (successCount === 0 && errors.length > 0) {
      ElMessage.error(`导入失败：${errors[0]}`)
    }
    
    closeImportDialog()
    loadProducts()
  } catch (error) {
    // 错误已处理
  } finally {
    importing.value = false
  }
}

function getTrendIcon(trend?: string) {
  if (trend === 'up') return Top
  if (trend === 'down') return Bottom
  return Refresh
}

function getTrendClass(trend?: string) {
  if (trend === 'up') return 'trend-up'
  if (trend === 'down') return 'trend-down'
  return 'trend-stable'
}

// ========== 分类管理函数 ==========

function openCategoryDialog() {
  isCategoryEditing.value = false
  editingCategoryId.value = null
  categoryForm.name = ''
  categoryForm.description = ''
  categoryDialogVisible.value = true
}

function openCategoryEditDialog(cat: Category) {
  isCategoryEditing.value = true
  editingCategoryId.value = cat.id
  categoryForm.name = cat.name
  categoryForm.description = cat.description || ''
  categoryDialogVisible.value = true
}

async function handleCategorySubmit() {
  if (!categoryForm.name.trim()) {
    ElMessage.warning('请输入分类名称')
    return
  }
  
  try {
    if (isCategoryEditing.value && editingCategoryId.value) {
      await categoryApi.update(editingCategoryId.value, {
        name: categoryForm.name.trim(),
        description: categoryForm.description.trim() || undefined
      })
      ElMessage.success('分类修改成功')
    } else {
      await categoryApi.create({
        name: categoryForm.name.trim(),
        description: categoryForm.description.trim() || undefined,
        store_id: storeStore.currentStoreId
      })
      ElMessage.success('分类创建成功')
    }
    categoryDialogVisible.value = false
    loadCategories()
  } catch (error) {
    // 错误已处理
  }
}

async function handleCategoryDelete(cat: Category) {
  try {
    await ElMessageBox.confirm(`确定要删除分类"${cat.name}"吗？`, '提示', {
      type: 'warning'
    })
    const res: any = await categoryApi.delete(cat.id)
    if (res.message) {
      ElMessage.success(res.message)
    } else {
      ElMessage.success('删除成功')
    }
    loadCategories()
  } catch (error: any) {
    if (error?.response?.data?.detail) {
      ElMessage.error(error.response.data.detail)
    }
  }
}

</script>

<template>
  <div class="products-page">
    <div class="page-header">
      <h1>商品管理</h1>
    </div>
    
    <!-- Tabs 切换 -->
    <el-tabs v-model="activeTab" class="main-tabs">
      <!-- 商品列表 Tab: 使用参考图中的 Rich List 样式 -->
      <el-tab-pane label="商品列表" name="products">
        <!-- 搜索栏 -->
        <el-card class="search-card" shadow="never">
          <el-form :inline="true" @submit.prevent="handleSearch" class="compact-form">
            <el-form-item>
              <el-input
                v-model="queryParams.search"
                placeholder="搜索商品名称 / 编号 / 别名"
                clearable
                :prefix-icon="Search"
                style="width: 280px"
              />
            </el-form-item>
            <el-form-item>
              <el-select
                v-model="queryParams.category_id"
                placeholder="所有分类"
                clearable
                style="width: 180px"
              >
                <el-option
                  v-for="cat in categories"
                  :key="cat.id"
                  :label="cat.name"
                  :value="cat.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="handleSearch" class="btn-glow">
                筛选
              </el-button>
              <el-button @click="queryParams.search = ''; queryParams.category_id = undefined; handleSearch()">
                重置
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      <!-- 操作栏 -->
      <div class="table-actions">
        <el-button type="primary" size="large" @click="openAddDialog" class="btn-glow">
          <el-icon><Plus /></el-icon> 新增单个商品
        </el-button>
        <el-button size="large" @click="openImportDialog">
          <el-icon><Upload /></el-icon> 批量导入 (Excel)
        </el-button>
      </div>

      <div class="rich-list-container" v-loading="loading">
        <div v-for="product in products" :key="product.id" class="rich-list-item">
          <!-- 左侧：图标/头像 -->
          <div class="item-avatar">
            <el-avatar :size="64" shape="circle" :src="`https://api.dicebear.com/7.x/initials/svg?seed=${product.name}`" />
          </div>

          <!-- 中间：主要信息 -->
          <div class="item-main-info">
            <div class="item-header">
              <span class="item-title">{{ product.name }}</span>
              <el-tag v-if="product.status === 1" type="success" size="small">在售中</el-tag>
              <el-tag v-else type="info" size="small">已下架</el-tag>
              
              <el-tag v-if="product.trend === 'up'" type="danger" size="small" effect="plain" class="trend-badge">
                 潜力品种 <el-icon><Top /></el-icon>
              </el-tag>
            </div>

            <div class="item-meta">
              <span>编号: <strong>{{ product.code }}</strong></span>
              <span v-if="product.pack_code">包码: <strong>{{ product.pack_code }}</strong></span>
              <span v-if="product.alias">别名: {{ product.alias }}</span>
              <span v-if="product.category_name">类目: <el-tag size="small" type="warning" effect="light">{{ product.category_name }}</el-tag></span>
              <span style="color: var(--primary-color); font-weight: 600">
                参考售价: ¥{{ (product.store_selling_price || product.selling_price || 0).toFixed(2) }}
                <el-tag v-if="product.store_selling_price" size="small" type="success" effect="plain" class="ml-1">门店价</el-tag>
                <el-tag v-if="product.pack_price" size="small" type="info" effect="dark" class="ml-1" style="background-color: #f3f4f6; color: #4b5563; border: none">
                  包价: ¥{{ product.pack_price.toFixed(2) }}
                </el-tag>
              </span>
              <div v-if="product.description" class="item-description-preview">
                <el-icon><InfoFilled /></el-icon> {{ product.description.length > 50 ? product.description.slice(0, 50) + '...' : product.description }}
              </div>
            </div>

            <!-- 数据指标栏 (价值分析) -->
            <div class="metric-section">
              <div class="metric-item">
                <span class="metric-label">当前库存</span>
                <span class="metric-value">{{ product.stock_quantity }} 件</span>
              </div>
              <div class="metric-item">
                <span class="metric-label">库存价值 (行情)</span>
                <span class="metric-value highlighted">¥{{ (product.stock_value_current || 0).toLocaleString() }}</span>
              </div>
              <div class="metric-item">
                <span class="metric-label">商单价值 (行情)</span>
                <span class="metric-value highlighted">¥{{ (product.current_price || 0).toLocaleString() }}</span>
              </div>
              <div class="metric-item">
                <span class="metric-label">预测库存价值</span>
                <span class="metric-value blue">¥{{ (product.stock_value_predicted || 0).toLocaleString() }}</span>
              </div>
              <div class="metric-item">
                <span class="metric-label">预测商单价格</span>
                <span :class="['metric-value', getTrendClass(product.trend)]">
                  {{ product.predicted_price ? `¥${product.predicted_price.toLocaleString()}` : '暂无数据' }}
                  <el-icon v-if="product.predicted_price"><component :is="getTrendIcon(product.trend)" /></el-icon>
                </span>
              </div>
            </div>
          </div>

          <!-- 右侧：按钮组 (模仿参考图) -->
          <div class="item-actions">
            <el-button type="primary" plain @click="openEditDialog(product)">编辑详情</el-button>
            <el-button type="primary" plain @click="$router.push(`/prediction?id=${product.id}`)">价格分析</el-button>
            <el-button type="info" plain @click="openReport(product)">数据报表</el-button>
            <el-button type="danger" link @click="handleDelete(product)" style="margin-top: 8px">删除商品</el-button>
          </div>
        </div>

        <el-empty v-if="products.length === 0" description="未找到匹配的商品" />
      </div>

      <el-pagination
        v-model:current-page="queryParams.page"
        :page-size="queryParams.page_size"
        :total="total"
        layout="total, prev, pager, next"
        @current-change="handlePageChange"
        style="margin-top: 32px; justify-content: center;"
      />
    </el-tab-pane>
      
      <!-- 分类管理 Tab -->
      <el-tab-pane label="分类管理" name="categories">
        <div class="table-actions">
          <el-button type="primary" @click="openCategoryDialog">
            <el-icon><Plus /></el-icon> 新增分类
          </el-button>
        </div>
        
        <el-card>
          <el-table :data="categories" v-loading="categoryLoading">
            <el-table-column prop="id" label="ID" width="80" />
            <el-table-column prop="name" label="分类名称" min-width="200">
              <template #default="{ row }">
                <el-tag type="info" size="large">{{ row.name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="text-gray">{{ row.description || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180" fixed="right">
              <template #default="{ row }">
                <el-button type="primary" link size="small" @click="openCategoryEditDialog(row)">
                  <el-icon><EditPen /></el-icon> 编辑
                </el-button>
                <el-button type="danger" link size="small" @click="handleCategoryDelete(row)">
                  <el-icon><Delete /></el-icon> 删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          
          <el-empty v-if="categories.length === 0" description="暂无分类，请添加" />
        </el-card>
      </el-tab-pane>
    </el-tabs>
    
    <!-- 数据报表对话框 -->
    <el-dialog 
      v-model="reportDialogVisible" 
      :title="`数据报表 - ${selectedProductForReport?.name || ''}`" 
      width="900px"
      class="premium-dialog"
      append-to-body
      destroy-on-close
    >
      <div v-loading="reportLoading" style="min-height: 400px; padding: 0 4px">
        <div class="report-header-tools mb-6">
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
        </div>
        
        <template v-if="selectedProductForReport && reportData.summary">
          <!-- 库存评估与预测 -->
          <div class="report-section" style="margin-top: 0">
            <div class="section-header">
              <span class="title">库存评估与市场预测</span>
            </div>
            <el-row :gutter="12">
              <el-col :span="4">
                <div class="report-stat-mini highlight">
                  <div class="label">当前库存</div>
                  <div class="value">{{ reportData.summary?.current_stock || 0 }} 件</div>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="report-stat-mini">
                  <div class="label">库存价值 (行情)</div>
                  <div class="value">¥{{ (reportData.summary?.stock_value_current || 0).toLocaleString() }}</div>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="report-stat-mini">
                  <div class="label">当前单价 (行情)</div>
                  <div class="value">¥{{ (reportData.summary?.current_price || 0).toLocaleString() }}</div>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="report-stat-mini success">
                  <div class="label">预测库存价值</div>
                  <div class="value">¥{{ (reportData.summary?.stock_value_predicted || 0).toLocaleString() }}</div>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="report-stat-mini success">
                  <div class="label">预测价格 / 变化</div>
                  <div class="value">
                    ¥{{ (reportData.summary?.predicted_price || 0).toLocaleString() }}
                    <span :class="['trend-mini', (reportData.summary?.daily_change_pct || 0) >= 0 ? 'up' : 'down']">
                      {{ (reportData.summary?.daily_change_pct || 0) >= 0 ? '+' : '' }}{{ (reportData.summary?.daily_change_pct || 0).toFixed(2) }}%
                    </span>
                  </div>
                </div>
              </el-col>
            </el-row>
          </div>

          <!-- 深度市场技术指标 -->
          <div class="report-section" style="margin-top: 20px">
            <div class="section-header">
              <span class="title">高级市场深度分析 (Technical Depth)</span>
              <el-tag :type="reportData.summary?.risk_level === '低风险' ? 'success' : (reportData.summary?.risk_level === '中风险' ? 'warning' : 'danger')" effect="dark" size="small">
                {{ reportData.summary?.risk_level || '评估中' }}
              </el-tag>
            </div>
            <div class="deep-analysis-card">
              <el-row :gutter="20">
                <el-col :span="8">
                  <div class="indicator-group">
                    <div class="indicator-item">
                      <span class="label">动量强度 (Strength)</span>
                      <div class="progress-wrapper">
                        <el-progress 
                          :percentage="reportData.summary?.strength_index || 50" 
                          :status="(reportData.summary?.strength_index > 70) ? 'success' : (reportData.summary?.strength_index < 30 ? 'exception' : '')"
                          :stroke-width="10"
                        />
                        <span class="indicator-val">{{ reportData.summary?.strength_index || 50 }} / 100</span>
                      </div>
                    </div>
                  </div>
                </el-col>
                <el-col :span="16">
                  <div class="technical-grid">
                    <div class="tech-item">
                      <span class="label">价格阻力位 (Resistance)</span>
                      <span class="value resistance">¥{{ (reportData.summary?.resistance_price || 0).toFixed(2) }}</span>
                    </div>
                    <div class="tech-item">
                      <span class="label">历史均价 (Avg)</span>
                      <span class="value">¥{{ (reportData.summary?.avg_price_history || 0).toFixed(2) }}</span>
                    </div>
                    <div class="tech-item">
                      <span class="label">价格支撑位 (Support)</span>
                      <span class="value support">¥{{ (reportData.summary?.support_price || 0).toFixed(2) }}</span>
                    </div>
                  </div>
                </el-col>
              </el-row>
            </div>
          </div>

          <el-divider />

          <!-- 30天表现摘要 -->
          <div class="report-section">
            <div class="section-header">
              <span class="title">统计区间收益分析</span>
              <el-tag type="info" effect="plain" round>
                统计区间: {{ reportData.summary?.start_date ? new Date(reportData.summary.start_date).toLocaleDateString() : new Date(Date.now() - reportDays * 24 * 60 * 60 * 1000).toLocaleDateString() }} - 至今
              </el-tag>
            </div>
            <el-row :gutter="16">
              <el-col :span="6">
                <div class="report-stat-mini">
                  <div class="label">进货总量</div>
                  <div class="value">{{ reportData.summary?.purchase_qty || 0 }} <span style="font-size: 12px; font-weight: normal">件</span></div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="report-stat-mini">
                  <div class="label">进货总额</div>
                  <div class="value">¥{{ (reportData.summary?.purchase_amount || 0).toLocaleString() }}</div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="report-stat-mini">
                  <div class="label">回收总量</div>
                  <div class="value">{{ reportData.summary?.recycle_qty || 0 }} <span style="font-size: 12px; font-weight: normal">件</span></div>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="report-stat-mini success">
                  <div class="label">净利润</div>
                  <div class="value">¥{{ (reportData.summary?.recycle_profit || 0).toLocaleString() }}</div>
                </div>
              </el-col>
            </el-row>

            <!-- 趋势图表 -->
            <div v-if="reportChartOptions" class="chart-card">
              <VChart class="chart" :option="reportChartOptions" autoresize />
            </div>
          </div>

          <el-divider />

          <!-- 详细记录明细 -->
          <el-row :gutter="24">
            <el-col :span="12">
              <div class="report-section">
                <div class="section-header">
                  <span class="title">进货记录 (最近5笔)</span>
                </div>
                <el-table :data="reportData.purchases" stripe size="small" border>
                  <el-table-column prop="purchase_date" label="日期" width="110">
                    <template #default="{ row }">
                      {{ new Date(row.purchase_date).toLocaleDateString() }}
                    </template>
                  </el-table-column>
                  <el-table-column prop="total_quantity" label="数量" width="70" />
                  <el-table-column prop="total_amount" label="金额">
                    <template #default="{ row }">
                      ¥{{ (row.total_amount ?? 0).toLocaleString() }}
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-col>
            <el-col :span="12">
              <div class="report-section">
                <div class="section-header">
                  <span class="title">回收记录 (最近5笔)</span>
                </div>
                <el-table :data="reportData.recycles" stripe size="small" border>
                  <el-table-column prop="recycle_date" label="日期" width="110">
                    <template #default="{ row }">
                      {{ new Date(row.recycle_date).toLocaleDateString() }}
                    </template>
                  </el-table-column>
                  <el-table-column prop="total_quantity" label="数量" width="70" />
                  <el-table-column prop="total_profit" label="利润">
                    <template #default="{ row }">
                      <span :class="(row.total_profit ?? 0) >= 0 ? 'profit-up' : 'profit-down'">
                        ¥{{ (row.total_profit ?? 0).toLocaleString() }}
                      </span>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-col>
          </el-row>
        </template>
      </div>
      <template #footer>
        <el-button @click="reportDialogVisible = false">关闭报表</el-button>
      </template>
    </el-dialog>

    <!-- 新增/编辑对话框 -->
    <el-dialog 
      v-model="dialogVisible" 
      :title="dialogTitle" 
      width="600px"
      class="premium-dialog"
      append-to-body
      destroy-on-close
    >
      <el-form :model="form" label-position="top">
        <div class="form-grid">
          <el-form-item label="商品编号" required>
            <el-input v-model="form.code" :disabled="!!editingId" placeholder="示例: SKU-001" />
          </el-form-item>
          <el-form-item label="商品名称" required>
            <el-input v-model="form.name" placeholder="请输入商品全称" />
          </el-form-item>
          <el-form-item label="商品别名">
            <el-input v-model="form.alias" placeholder="简称/拼音缩写" />
          </el-form-item>
          <el-form-item label="所属分类">
            <el-select v-model="form.category_id" placeholder="选择分类" clearable style="width: 100%">
              <el-option
                v-for="cat in categories"
                :key="cat.id"
                :label="cat.name"
                :value="cat.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="建议零售价 (条)">
            <el-input-number 
              v-model="form.selling_price" 
              :min="0" 
              :precision="2" 
              :controls="false" 
              placeholder="0.00" 
              style="width: 100%" 
            />
          </el-form-item>
          <el-row :gutter="20">
            <el-col :span="12">
              <el-form-item label="包条码">
                <el-input v-model="form.pack_code" placeholder="单包条码（选填）" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="包价格">
                <el-input-number v-model="form.pack_price" :precision="2" :step="0.5" :min="0" :controls="false" style="width: 100%" placeholder="单包售价" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-form-item label="商品状态">
            <el-segmented
              v-model="form.status"
              :options="[
                { label: '启用', value: 1 },
                { label: '停用', value: 0 }
              ]"
              style="width: 100%"
            />
          </el-form-item>
          <el-form-item label="备注/描述" class="full-width">
            <el-input 
              v-model="form.description" 
              type="textarea" 
              :rows="3" 
              placeholder="在此输入商品详细描述、存放位置或特殊属性..." 
            />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" size="large" @click="handleSubmit" style="padding-left: 32px; padding-right: 32px">
          保存更改
        </el-button>
      </template>
    </el-dialog>
    
    <!-- Excel 导入对话框（带预览） -->
    <el-dialog 
      v-model="importDialogVisible" 
      :title="importStep === 'upload' ? 'Excel导入商品' : '预览导入数据'" 
      :width="importStep === 'upload' ? '500px' : '800px'"
      :close-on-click-modal="false"
      append-to-body
      destroy-on-close
      @closed="closeImportDialog"
    >
      <!-- 上传步骤 -->
      <template v-if="importStep === 'upload'">
        <el-upload
          ref="uploadRef"
          drag
          accept=".xlsx,.xls"
          :auto-upload="false"
          :on-change="handleFileChange"
          :limit="1"
          :show-file-list="false"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">将文件拖到此处，或<em>点击上传</em></div>
          <template #tip>
            <div class="el-upload__tip">
              支持 .xlsx / .xls 格式，列顺序：编号、名称、别名、分类
            </div>
          </template>
        </el-upload>
      </template>
      
      <!-- 预览步骤 -->
      <template v-else>
        <!-- 统计信息 -->
        <div class="preview-stats">
          <el-tag type="info" size="large">共 {{ previewStats.total }} 条</el-tag>
          <el-tag type="success" size="large">有效 {{ previewStats.valid }} 条</el-tag>
          <el-tag v-if="previewStats.error > 0" type="danger" size="large">
            错误 {{ previewStats.error }} 条
          </el-tag>
        </div>
        
        <!-- 预览表格 -->
        <el-table 
          :data="previewData" 
          max-height="400"
          :row-class-name="({ row }: { row: PreviewRow }) => row.isValid ? '' : 'error-row'"
        >
          <el-table-column type="index" label="#" width="50" />
          <el-table-column prop="code" label="编号" width="120" />
          <el-table-column prop="name" label="名称" min-width="150" />
          <el-table-column prop="alias" label="别名" width="120" />
          <el-table-column prop="category" label="分类" width="100" />
          <el-table-column label="状态" width="150">
            <template #default="{ row }">
              <el-tag v-if="row.isValid" type="success" size="small">
                <el-icon><Check /></el-icon> 待导入
              </el-tag>
              <el-tooltip v-else :content="row.errorMsg" placement="top">
                <el-tag type="danger" size="small">
                  <el-icon><Close /></el-icon> {{ row.errorMsg }}
                </el-tag>
              </el-tooltip>
            </template>
          </el-table-column>
        </el-table>
      </template>
      
      <template #footer>
        <template v-if="importStep === 'upload'">
          <el-button @click="closeImportDialog">取消</el-button>
        </template>
        <template v-else>
          <el-button @click="goBackToUpload">
            <el-icon><ArrowLeft /></el-icon> 重新选择
          </el-button>
          <el-button 
            type="primary" 
            @click="confirmImport" 
            :loading="importing"
            :disabled="previewStats.valid === 0"
          >
            <el-icon><Upload /></el-icon> 确认导入 ({{ previewStats.valid }} 条)
          </el-button>
        </template>
      </template>
    </el-dialog>
    
    <!-- 分类对话框 -->
    <el-dialog v-model="categoryDialogVisible" :title="isCategoryEditing ? '编辑分类' : '新增分类'" width="400px" append-to-body destroy-on-close>
      <el-form :model="categoryForm" label-width="80px">
        <el-form-item label="名称" required>
          <el-input v-model="categoryForm.name" placeholder="请输入分类名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="categoryForm.description" type="textarea" :rows="3" placeholder="请输入分类描述（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="categoryDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleCategorySubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.main-tabs {
  margin-top: -8px;
}

.main-tabs :deep(.el-tabs__header) {
  margin-bottom: 16px;
}

.main-tabs :deep(.el-tabs__item) {
  font-size: 15px;
  font-weight: 500;
}

.search-card {
  margin-bottom: 16px;
}

.text-gray {
  color: #999;
}

.trend-up {
  color: var(--success-color);
}

.trend-down {
  color: var(--danger-color);
}

.trend-stable {
  color: var(--info-color);
}

.trend-mini {
  font-size: 13px;
  font-weight: 700;
  margin-left: 6px;
  font-family: 'Inter', sans-serif;
}

.trend-mini.up {
  color: var(--success-color);
}

.trend-mini.down {
  color: var(--danger-color);
}

/* 报表相关样式优化 */
.report-summary {
  margin-bottom: 24px;
}

.report-stat-mini {
  padding: 16px;
  background: white;
  border-radius: 16px;
  text-align: center;
  border: 1px solid #f1f5f9;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
  transition: transform 0.2s;
}

.report-stat-mini:hover {
  transform: translateY(-2px);
}

.report-stat-mini.highlight {
  background: linear-gradient(135deg, #eff6ff, #dbeafe);
  border-color: #bfdbfe;
}

.report-stat-mini.success {
  background: linear-gradient(135deg, #f0fdf4, #dcfce7);
  border-color: #bbf7d0;
}

.report-stat-mini .label {
  font-size: 12px;
  color: #64748b;
  margin-bottom: 6px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.report-stat-mini .value {
  font-size: 20px;
  font-weight: 800;
  color: #1e293b;
}

.report-stat-mini.success .value {
  color: #10b981;
}

.report-section {
  margin-top: 24px;
}

.report-section .section-header {
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.report-section .section-header .title {
  font-size: 16px;
  font-weight: 700;
  color: #334155;
  display: flex;
  align-items: center;
  gap: 8px;
}

.report-section .section-header .title::before {
  content: '';
  width: 4px;
  height: 16px;
  background: var(--primary-color);
  border-radius: 2px;
}

/* 深度分析卡片样式 */
.deep-analysis-card {
  background: #ffffff;
  border: 1px solid #f1f5f9;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 1px 2px rgba(0,0,0,0.03);
}

.indicator-group {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.indicator-item .label {
  font-size: 13px;
  color: #64748b;
  margin-bottom: 8px;
  display: block;
}

.progress-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;
}

.progress-wrapper :deep(.el-progress) {
  flex: 1;
}

.indicator-val {
  font-size: 12px;
  font-weight: 700;
  color: #334155;
  min-width: 50px;
}

.technical-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.tech-item {
  background: #f8fafc;
  padding: 12px;
  border-radius: 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  border: 1px solid #f1f5f9;
}

.tech-item .label {
  font-size: 11px;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.tech-item .value {
  font-size: 16px;
  font-weight: 700;
  color: #1e293b;
}

.tech-item .value.resistance { color: #ef4444; }
.tech-item .value.support { color: #10b981; }

.chart-card {
  height: 300px;
  width: 100%;
  margin-top: 16px;
  padding: 12px;
  background: #f8fafc;
  border-radius: 16px;
}

.premium-dialog :deep(.el-dialog) {
  border-radius: 20px;
  overflow: hidden;
}

.premium-dialog :deep(.el-dialog__header) {
  margin-right: 0;
  padding: 20px 24px;
  border-bottom: 1px solid #f1f5f9;
}

.premium-dialog :deep(.el-dialog__title) {
  font-weight: 700;
}

.error-row {
  background-color: #fff2f0 !important;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 0 20px;
}

.full-width {
  grid-column: span 2;
}

.profit-up {
  color: #10b981;
  font-weight: 600;
}

.profit-down {
  color: #ef4444;
  font-weight: 600;
}

.item-description-preview {
  margin-top: 8px;
  font-size: 13px;
  color: #64748b;
  display: flex;
  align-items: center;
  gap: 4px;
  background: #f8fafc;
  padding: 4px 12px;
  border-radius: 6px;
  border-left: 3px solid #e2e8f0;
}

/* 分类统计列表样式 */
.stat-simple {
  display: flex;
  flex-direction: column;
}

.stat-simple .main {
  font-weight: 600;
  color: #1e293b;
}

.stat-simple .sub {
  font-size: 11px;
  color: #94a3b8;
}

.stat-money {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

.stat-money .val {
  font-weight: 700;
  font-family: 'Inter', sans-serif;
  color: #c2410c; /* 橙红色体现价值 */
}

.stat-money.blue .val {
  color: #2563eb; /* 蓝色体现预测 */
}

.stat-money .label {
  font-size: 11px;
  color: #64748b;
  margin-top: 2px;
}
.report-header-tools {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.flex { display: flex; }
.items-center { align-items: center; }
.gap-4 { gap: 16px; }
.mb-6 { margin-bottom: 24px; }
</style>


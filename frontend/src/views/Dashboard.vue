<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { inventoryApi, recycleApi } from '@/api'
import { useUserStore } from '@/stores/user'
import { useStoreStore } from '@/stores/store'
import { watch } from 'vue'

const userStore = useUserStore()
const storeStore = useStoreStore()

// 统计数据
const overview = ref({
  sku_count: 0,
  total_quantity: 0,
  total_profit_30d: 0,
  total_stock_value: 0
})

// 最近回收记录
const recentRecycles = ref<any[]>([])
const loading = ref(false)

async function loadData() {
  loading.value = true
  try {
    const storeId = storeStore.currentStoreId
    // 获取库存总览
    const overviewRes: any = await inventoryApi.getOverview({ store_id: storeId })
    overview.value = overviewRes
    
    // 获取最近回收记录
    const recycleRes: any = await recycleApi.getList({ 
      page: 1, 
      page_size: 5,
      store_id: storeId
    })
    recentRecycles.value = recycleRes.items || []
  } catch (error) {
    console.error('加载数据失败:', error)
  } finally {
    loading.value = false
  }
}

watch(() => storeStore.currentStoreId, () => {
  loadData()
})

onMounted(() => {
  loadData()
})

function formatNumber(num: number): string {
  return num.toLocaleString('zh-CN')
}

function formatCurrency(num: number): string {
  return `¥${num.toLocaleString('zh-CN', { minimumFractionDigits: 2 })}`
}
</script>

<template>
  <div class="dashboard-page" v-loading="loading">
    <div class="welcome-header card">
      <div class="welcome-left">
        <h1 class="welcome-title">欢迎回来，{{ userStore.user?.username }} 👋</h1>
        <p class="welcome-desc">以下是今日系统的核心数据指标摘要。</p>
      </div>
      <div class="welcome-right">
        <el-button type="primary" size="large" @click="$router.push('/purchases')">
          <el-icon><Plus /></el-icon> 新增进货
        </el-button>
      </div>
    </div>
    
    <!-- 统计卡片 -->
    <el-row :gutter="24" class="stat-row">
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card">
          <div class="stat-badge" style="background: rgba(99, 102, 241, 0.1); color: #6366f1;">
            <el-icon :size="20"><Goods /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-value">{{ formatNumber(overview.sku_count) }}</div>
            <div class="stat-label">
              有库存品种数 
              <span class="trend-tag trend-up">+2.4%</span>
            </div>
          </div>
        </div>
      </el-col>
      
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card">
          <div class="stat-badge" style="background: rgba(16, 185, 129, 0.1); color: #10b981;">
            <el-icon :size="20"><Box /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-value">{{ formatNumber(overview.total_quantity) }}</div>
            <div class="stat-label">
              剩余商品总数
              <span class="trend-tag trend-stable">稳定</span>
            </div>
          </div>
        </div>
      </el-col>
      
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card">
          <div class="stat-badge" style="background: rgba(245, 158, 11, 0.1); color: #f59e0b;">
            <el-icon :size="20"><TrendCharts /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-value">{{ formatCurrency(overview.total_profit_30d) }}</div>
            <div class="stat-label">
              近30日总收益
              <span class="trend-tag trend-up">+12%</span>
            </div>
          </div>
        </div>
      </el-col>
      
      <el-col :xs="24" :sm="12" :lg="6">
        <div class="stat-card">
          <div class="stat-badge" style="background: rgba(239, 68, 68, 0.1); color: #ef4444;">
            <el-icon :size="20"><Wallet /></el-icon>
          </div>
          <div class="stat-content">
            <div class="stat-value">{{ formatCurrency(overview.total_stock_value) }}</div>
            <div class="stat-label">
              总库存价值
              <span class="trend-tag trend-down">-5.2%</span>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>
    
    <!-- 最近回收记录 -->
    <el-card class="recent-card" shadow="never">
      <template #header>
        <div class="card-header">
          <div class="header-main">
            <span class="header-icon"><el-icon><Timer /></el-icon></span>
            <span class="header-text">最近回收记录 ({{ recentRecycles.length }})</span>
          </div>
          <el-button type="primary" link @click="$router.push('/recycles')">
            查看全部 <el-icon class="el-icon--right"><ArrowRight /></el-icon>
          </el-button>
        </div>
      </template>
      
      <!-- 最近回收记录: 使用 Rich Card List 样式 -->
      <div class="rich-list-container compact">
        <div v-for="record in recentRecycles" :key="record.id" class="rich-list-item mini">
          <!-- 小头像 -->
          <div class="item-avatar mini">
             <el-avatar :size="40" shape="circle" :src="`https://api.dicebear.com/7.x/initials/svg?seed=${record.product_name}`" />
          </div>

          <div class="item-main-info">
            <div class="item-header">
              <span class="item-title mini">{{ record.product_name }}</span>
              <el-tag size="small" type="info" effect="plain">{{ record.product_code }}</el-tag>
            </div>
            <div class="item-meta mini">
              <span>{{ new Date(record.recycle_date.replace(' ', 'T')).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) }}</span>
              <span>数量: <strong>{{ record.quantity }}</strong></span>
            </div>
          </div>

          <div class="metric-section mini">
            <div class="metric-item">
              <span class="metric-label">金额</span>
              <span class="metric-value mini">¥{{ (record.recycle_price || 0).toFixed(2) }}</span>
            </div>
            <div class="metric-item">
              <span class="metric-label">预期收益</span>
              <span :class="['metric-value mini', (record.actual_profit || 0) >= 0 ? 'trend-up' : 'trend-down']">
                {{ (record.actual_profit || 0) >= 0 ? '+' : '' }}¥{{ (record.actual_profit || 0).toFixed(2) }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <el-empty v-if="recentRecycles.length === 0 && !loading" description="暂无回收记录" />
    </el-card>
  </div>
</template>

<style scoped>
/* 局部缩小的富列表样式 */
.rich-list-item.mini {
  padding: 12px 16px;
  gap: 12px;
  border-radius: 12px;
}

.item-avatar.mini {
  width: 40px;
  height: 40px;
  margin-right: 0;
}

.item-title.mini {
  font-size: 15px;
}

.item-meta.mini {
  margin-bottom: 0;
  gap: 12px;
}

.metric-section.mini {
  padding: 8px 12px;
  gap: 20px;
  margin-top: 0;
}

.metric-value.mini {
  font-size: 14px;
}

.dashboard-page {
  max-width: 1400px;
  margin: 0 auto;
}

.welcome-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 32px;
  background: var(--primary-gradient);
  border: none;
  color: #fff;
}

.welcome-title {
  font-size: 26px;
  font-weight: 800;
  margin-bottom: 8px;
  color: #fff !important;
}

.welcome-desc {
  font-size: 15px;
  opacity: 0.9;
}

.welcome-right .el-button {
  background: #fff;
  border: none;
  color: var(--primary-color);
  font-weight: 800;
  height: 48px;
  padding: 0 24px;
}

.stat-row {
  margin-bottom: 16px;
}

.stat-row .el-col {
  margin-bottom: 24px;
}

.stat-badge {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
}

.stat-content {
  flex: 1;
}

.stat-label {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 4px;
}

.trend-tag.trend-stable {
  background: #f1f5f9;
  color: var(--text-tertiary);
}

.recent-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-main {
  display: flex;
  align-items: center;
  gap: 12px;
}

.header-icon {
  width: 32px;
  height: 32px;
  background: var(--primary-light);
  color: var(--primary-color);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.header-text {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
}

.product-name-cell {
  font-weight: 600;
  color: var(--text-primary);
}

.price-cell {
  color: var(--text-secondary);
  font-family: 'Consolas', monospace;
}

.profit-tag {
  font-weight: 800;
  padding: 4px 10px;
  border-radius: 8px;
}

.time-cell {
  color: var(--text-tertiary);
  font-size: 13px;
}
</style>

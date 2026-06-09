<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useStoreStore } from '@/stores/store'
import { ElMessageBox } from 'element-plus'
import { onMounted } from 'vue'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const storeStore = useStoreStore()

const isCollapse = ref(false)

const allMenuItems = [
  { path: '/dashboard', title: '库存总览', icon: 'DataBoard' },
  { path: '/products', title: '商品管理', icon: 'Goods' },
  { path: '/purchases', title: '进货管理', icon: 'ShoppingCart' },
  { path: '/recycles', title: '回收管理', icon: 'Sell' },
  { path: '/inventory', title: '库存查询', icon: 'Box' },
  { path: '/prediction', title: '价格预测', icon: 'TrendCharts' },
  { path: '/stores', title: '门店管理', icon: 'Shop' }
]

const menuItems = computed(() => {
  return allMenuItems.filter(item => {
    // 只有超级管理员可以看到门店管理
    if (item.path === '/stores') {
      return userStore.isSuperAdmin
    }
    
    // 如果不是超级管理员，且没有任何门店权限，则过滤掉业务功能菜单
    if (!userStore.isSuperAdmin && storeStore.stores.length === 0) {
      const restrictedPaths = ['/products', '/purchases', '/recycles', '/inventory', '/prediction']
      if (restrictedPaths.includes(item.path)) {
        return false
      }
    }
    
    return true
  })
})

onMounted(() => {
  storeStore.fetchStores()
  userStore.fetchUser()
})

const activeMenu = computed(() => route.path)

function handleLogout() {
  ElMessageBox.confirm('确定要退出登录吗？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    userStore.logout()
    router.push('/login')
  }).catch(() => {})
}
</script>

<template>
  <el-container class="main-layout">
    <!-- 侧边栏 -->
    <el-aside :width="isCollapse ? '80px' : '260px'" class="aside">
      <div class="logo">
        <span v-if="!isCollapse" class="logo-text">智能进销存</span>
        <span v-else class="logo-mini">进</span>
      </div>
      
      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapse"
        router
        class="side-menu"
        :collapse-transition="false"
      >
        <el-menu-item v-for="item in menuItems" :key="item.path" :index="item.path">
          <el-icon><component :is="item.icon" /></el-icon>
          <template #title>{{ item.title }}</template>
        </el-menu-item>
      </el-menu>
    </el-aside>
    
    <!-- 主内容区 -->
    <el-container class="content-container">
      <!-- 顶部栏 -->
      <el-header class="header">
        <div class="header-left">
          <el-button 
            link 
            @click="isCollapse = !isCollapse"
            class="collapse-btn"
          >
            <el-icon :size="24">
              <component :is="isCollapse ? 'Expand' : 'Fold'" />
            </el-icon>
          </el-button>
          
          <!-- 面包屑 (可选，或者直接显示标题) -->
          <h2 class="page-title">{{ route.meta.title }}</h2>

          <!-- 门店切换器 -->
          <div class="store-switcher">
            <template v-if="storeStore.stores.length > 0">
              <el-select
                v-model="storeStore.currentStoreId"
                placeholder="选择门店"
                style="width: 160px"
                @change="storeStore.setCurrentStore"
              >
                <el-option
                  v-for="item in storeStore.stores"
                  :key="item.id"
                  :label="item.name"
                  :value="item.id"
                />
              </el-select>
            </template>
            <template v-else-if="!storeStore.loading">
              <el-tooltip content="您当前未被分配任何门店，请联系系统管理员分配权限" placement="bottom">
                <el-tag type="danger" effect="dark" class="no-store-tag">
                  <el-icon><Warning /></el-icon> 暂无门店权限
                </el-tag>
              </el-tooltip>
            </template>
          </div>
        </div>
        
        <div class="header-right">
          <el-button @click="router.push('/m')" circle icon="Cellphone" title="切换到移动端" />
          
          <el-badge is-dot class="notice-badge">
             <el-button circle icon="Bell" />
          </el-badge>
        
          <el-dropdown trigger="click">
            <div class="user-info-card">
              <el-avatar :size="36" icon="UserFilled" class="user-avatar" />
              <div class="user-meta">
                <span class="username">{{ userStore.user?.username }}</span>
                <span class="role-tag">
                  {{ userStore.user?.role === 'super_admin' ? '超级管理员' : (userStore.user?.role === 'admin' ? '门店管理员' : (userStore.user?.role === 'operator' ? '操作员' : '查看者')) }}
                </span>
              </div>
              <el-icon><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu class="user-dropdown">
                <el-dropdown-item @click="handleLogout">
                  <el-icon><SwitchButton /></el-icon>
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>
      
      <!-- 内容区 -->
      <el-main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.main-layout {
  height: 100vh;
  background-color: var(--bg-color);
}

.aside {
  background-color: var(--sidebar-bg);
  border-right: 1px solid var(--border-color);
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  flex-direction: column;
  z-index: 10;
  box-shadow: 4px 0 24px rgba(0, 0, 0, 0.02);
}

.logo {
  height: 80px;
  display: flex;
  align-items: center;
  padding: 0 24px;
  color: var(--primary-color);
  font-size: 22px;
  font-weight: 900;
  letter-spacing: -0.5px;
}

.logo-text {
  background: var(--primary-gradient);
  background-clip: text;
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.side-menu {
  border-right: none;
  background: transparent;
  flex: 1;
  padding: 12px 0;
}

/* 菜单项样式覆盖 */
:deep(.el-menu-item) {
  margin: 4px 12px;
  height: 48px;
  line-height: 48px;
  border-radius: var(--radius-sm);
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 600;
  transition: all 0.2s;
}

:deep(.el-menu-item:hover) {
  background-color: var(--primary-light);
  color: var(--primary-color);
}

:deep(.el-menu-item.is-active) {
  background: var(--primary-gradient);
  color: #fff;
  box-shadow: 0 8px 16px -4px rgba(99, 102, 241, 0.3);
}

:deep(.el-menu-item .el-icon) {
  font-size: 18px;
  margin-right: 12px;
  transition: transform 0.2s;
}

:deep(.el-menu-item.is-active .el-icon) {
  transform: scale(1.1);
}

/* 顶部栏 */
.header {
  height: 72px;
  background-color: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(20px) saturate(180%);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 40px;
  position: sticky;
  top: 0;
  z-index: 9;
  border-bottom: 1px solid rgba(241, 245, 249, 0.8);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 24px;
}

.collapse-btn {
  color: var(--text-tertiary);
  font-size: 20px;
  transition: color 0.2s;
}

.collapse-btn:hover {
  color: var(--primary-color);
}

.page-title {
  font-size: 18px;
  font-weight: 800;
  color: var(--text-primary);
  margin: 0;
  letter-spacing: -0.5px;
}

.store-switcher {
  margin-left: 12px;
}

:deep(.store-switcher .el-input__wrapper) {
  background-color: #f8fafc;
  box-shadow: none !important;
  border: 1px solid #e2e8f0;
  border-radius: 20px;
}

.no-store-tag {
  cursor: help;
  padding: 0 12px;
  height: 32px;
  border-radius: 20px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 700;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 28px;
}

.notice-badge :deep(.el-badge__content) {
  background-color: var(--danger-color);
  border: 2px solid #fff;
}

.notice-badge .el-button {
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-size: 22px;
}

.user-info-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 4px 16px 4px 6px;
  background: #ffffff;
  border-radius: 40px;
  border: 1px solid var(--border-color);
  cursor: pointer;
  transition: all 0.3s;
  box-shadow: var(--shadow-sm);
}

.user-info-card:hover {
  box-shadow: var(--shadow-md);
  border-color: rgba(99, 102, 241, 0.2);
}

.user-avatar {
  border: 2px solid var(--primary-light);
}

.user-meta {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}

.username {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
}

.role-tag {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-tertiary);
}

/* 内容区 */
.main-content {
  padding: 40px;
  background-color: var(--bg-color);
}

/* 路由切换动画 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>

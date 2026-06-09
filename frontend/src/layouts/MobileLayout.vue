<template>
  <div class="mobile-layout">
    <!-- 顶部标题栏 -->
    <van-nav-bar
      :title="title"
      :left-arrow="showBack"
      @click-left="onBack"
      fixed
      placeholder
    />

    <!-- 内容区域 -->
    <div class="mobile-content">
      <router-view v-slot="{ Component }">
        <transition name="fade" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </div>

    <!-- 底部导航栏 -->
    <van-tabbar v-model="active" route fixed placeholder>
      <van-tabbar-item to="/m/dashboard" icon="home-o">首页</van-tabbar-item>
      <template v-if="hasStoreAccess">
        <van-tabbar-item to="/m/price-scan" icon="search">扫码查价</van-tabbar-item>
        <van-tabbar-item to="/m/recycle-scan" icon="scan">回收扫码</van-tabbar-item>
        <van-tabbar-item to="/m/purchases" icon="records-o">待进货单</van-tabbar-item>
      </template>
    </van-tabbar>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useStoreStore } from '@/stores/store'

const route = useRoute()
const router = useRouter()

const userStore = useUserStore()
const storeStore = useStoreStore()

const active = ref(0)
const title = computed(() => route.meta.title as string || '智能库存')
const showBack = computed(() => route.path !== '/m/dashboard')

const hasStoreAccess = computed(() => {
  return userStore.isSuperAdmin || storeStore.stores.length > 0
})

onMounted(() => {
  storeStore.fetchStores()
  userStore.fetchUser()
})

const onBack = () => {
  router.back()
}
</script>

<style scoped>
.mobile-layout {
  min-height: 100vh;
  background-color: #f7f8fa;
}

.mobile-content {
  padding: 12px;
  padding-bottom: 60px; /* 为底部栏留空 */
}

/* 玻璃拟态导航栏 */
:deep(.van-tabbar) {
  background: rgba(255, 255, 255, 0.8) !important;
  backdrop-filter: blur(10px);
  border-top: 1px solid rgba(0, 0, 0, 0.05);
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>

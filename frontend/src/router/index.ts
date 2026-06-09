import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
    {
        path: '/login',
        name: 'Login',
        component: () => import('@/views/Login.vue'),
        meta: { title: '登录', requiresAuth: false }
    },
    {
        path: '/',
        component: () => import('@/layouts/MainLayout.vue'),
        redirect: '/dashboard',
        meta: { requiresAuth: true },
        children: [
            {
                path: 'dashboard',
                name: 'Dashboard',
                component: () => import('@/views/Dashboard.vue'),
                meta: { title: '库存总览', icon: 'DataBoard' }
            },
            {
                path: 'products',
                name: 'Products',
                component: () => import('@/views/Products.vue'),
                meta: { title: '商品管理', icon: 'Goods' }
            },
            {
                path: 'purchases',
                name: 'Purchases',
                component: () => import('@/views/Purchases.vue'),
                meta: { title: '进货管理', icon: 'ShoppingCart' }
            },
            {
                path: 'recycles',
                name: 'Recycles',
                component: () => import('@/views/Recycles.vue'),
                meta: { title: '回收管理', icon: 'Sell' }
            },
            {
                path: 'inventory',
                name: 'Inventory',
                component: () => import('@/views/Inventory.vue'),
                meta: { title: '库存查询', icon: 'Box' }
            },
            {
                path: 'prediction',
                name: 'PricePrediction',
                component: () => import('@/views/PricePrediction.vue'),
                meta: { title: '价格预测', icon: 'TrendCharts' }
            },
            {
                path: 'stores',
                name: 'Stores',
                component: () => import('@/views/StoreListView.vue'),
                meta: { title: '门店管理', icon: 'Shop' }
            }
        ]
    },
    {
        path: '/m',
        component: () => import('@/layouts/MobileLayout.vue'),
        redirect: '/m/dashboard',
        meta: { requiresAuth: true },
        children: [
            {
                path: 'dashboard',
                name: 'MobileDashboard',
                component: () => import('@/views/mobile/MobileDashboard.vue'),
                meta: { title: '工作台' }
            },
            {
                path: 'price-scan',
                name: 'PriceScan',
                component: () => import('@/views/mobile/PriceScan.vue'),
                meta: { title: '扫码查价' }
            },
            {
                path: 'recycle-scan',
                name: 'RecycleScan',
                component: () => import('@/views/mobile/RecycleScan.vue'),
                meta: { title: '回收扫码' }
            },
            {
                path: 'purchases',
                name: 'MobilePurchases',
                component: () => import('@/views/mobile/MobilePurchases.vue'),
                meta: { title: '待进货单' }
            },
            {
                path: 'inventory',
                name: 'MobileInventory',
                component: () => import('@/views/mobile/MobileInventory.vue'),
                meta: { title: '库存查询' }
            }
        ]
    }
]

const router = createRouter({
    history: createWebHistory(),
    routes
})

// 路由守卫
router.beforeEach((to, _from, next) => {
    // 设置页面标题
    document.title = `${to.meta.title || '首页'} - 智能进销存`

    const token = localStorage.getItem('token')

    if (to.meta.requiresAuth !== false && !token) {
        next('/login')
    } else if (to.path === '/login' && token) {
        next('/dashboard')
    } else {
        next()
    }
})

export default router

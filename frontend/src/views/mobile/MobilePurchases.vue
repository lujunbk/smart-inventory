<template>
  <div class="mobile-purchases">
    <van-pull-refresh v-model="refreshing" @refresh="onRefresh">
      <van-list
        v-model:loading="loading"
        :finished="finished"
        finished-text="没有更多了"
        @load="onLoad"
      >
        <van-cell-group inset v-for="order in orders" :key="order.order_id" :title="'单号: ' + order.order_id">
          <van-cell 
            :title="order.first_product_name" 
            :label="order.purchase_date"
            :value="'¥' + order.total_amount"
            is-link
            @click="showDetail(order)"
          />
        </van-cell-group>
      </van-list>
    </van-pull-refresh>

    <!-- 详情弹窗 -->
    <van-popup v-model:show="detailVisible" position="bottom" round class="detail-popup">
      <div class="popup-wrapper">
        <div class="detail-header">
          <h3>订单详情: {{ currentOrder?.order_id }}</h3>
        </div>
        <van-divider style="margin: 0" />
        <div class="detail-content">
          <van-cell v-for="item in currentOrderItems" :key="item.id" 
            :title="item.product_name" 
            :label="'单价: ¥' + item.purchase_price"
            :value="'x' + item.quantity" 
          />
        </div>
        <div class="detail-footer van-hairline--top">
          <van-button block type="primary" size="large" @click="detailVisible = false">确定</van-button>
        </div>
      </div>
    </van-popup>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { purchaseApi } from '@/api'
import { useStoreStore } from '@/stores/store'

const storeStore = useStoreStore()
const orders = ref<any[]>([])
const loading = ref(false)
const finished = ref(false)
const refreshing = ref(false)
const page = ref(1)

const detailVisible = ref(false)
const currentOrder = ref<any>(null)
const currentOrderItems = ref<any[]>([])

const onLoad = async () => {
  if (refreshing.value) {
    orders.value = []
    refreshing.value = false
    page.value = 1
  }

  try {
    const res: any = await purchaseApi.getOrders({
      page: page.value,
      page_size: 10,
      status: 'pending', // 仅查看待进货/计划中
      store_id: storeStore.currentStoreId
    })
    
    orders.value.push(...res.items)
    loading.value = false
    
    if (orders.value.length >= res.total) {
      finished.value = true
    } else {
      page.value++
    }
  } catch (err) {
    loading.value = false
    finished.value = true
  }
}

const onRefresh = () => {
  finished.value = false
  loading.value = true
  onLoad()
}

const showDetail = async (order: any) => {
  currentOrder.value = order
  try {
    const res: any = await purchaseApi.getOrderDetail(order.order_id)
    currentOrderItems.value = res.items
    detailVisible.value = true
  } catch (err) {
    console.error(err)
  }
}
</script>

<style scoped>
.mobile-purchases {
  padding-top: 10px;
}
.detail-popup {
  height: 70%;
}
.popup-wrapper {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.detail-header {
  padding: 16px;
  text-align: center;
  flex-shrink: 0;
}
.detail-content {
  flex: 1;
  overflow-y: auto;
  padding-bottom: 20px;
}
.detail-footer {
  padding: 16px;
  background: #fff;
  flex-shrink: 0;
  padding-bottom: calc(16px + var(--van-safe-area-bottom));
}
</style>

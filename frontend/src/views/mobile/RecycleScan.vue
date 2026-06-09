<template>
  <div class="recycle-scan">
    <div class="scan-section van-hairline--bottom">
      <div id="recycle-reader" style="width: 100%; min-height: 200px;"></div>
      <div style="padding: 10px;">
        <van-button type="primary" block icon="scan" @click="startScan">识别商品</van-button>
      </div>
    </div>

    <!-- 已扫描列表 -->
    <div class="list-section">
      <van-cell-group title="待回收清单" inset>
        <van-swipe-cell v-for="(item, index) in recycleItems" :key="index">
          <van-cell :title="item.name" :label="'单价: ¥' + item.price">
            <template #right-icon>
              <van-stepper v-model="item.quantity" theme="round" button-size="22" disable-input />
            </template>
          </van-cell>
          <template #right>
            <van-button square text="删除" type="danger" class="delete-button" @click="removeItem(index)" />
          </template>
        </van-swipe-cell>
        <van-cell v-if="recycleItems.length === 0" title="暂无商品" label="请点击下方按钮开始扫码" />
      </van-cell-group>
    </div>

    <!-- 底部操作 -->
    <div class="footer-action van-safe-area-bottom">
      <div class="sum">合计: <span class="total">¥{{ totalAmount }}</span></div>
      <van-button type="success" :disabled="recycleItems.length === 0" @click="submitRecycle">确认回收</van-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { Html5QrcodeScanner } from "html5-qrcode"
import { productApi, recycleApi } from '@/api'
import { showToast, showConfirmDialog } from 'vant'
import { useStoreStore } from '@/stores/store'

const storeStore = useStoreStore()
const recycleItems = ref<any[]>([])
let scanner: any = null

const totalAmount = computed(() => {
  return recycleItems.value.reduce((sum, item) => sum + (item.price * item.quantity), 0).toFixed(2)
})

const startScan = () => {
  if (scanner) {
    scanner.render(onScanSuccess, onScanFailure)
  }
}

const removeItem = (index: number) => {
  recycleItems.value.splice(index, 1)
}

function onScanSuccess(decodedText: string, _decodedResult: any) {
  productApi.getList({ search: decodedText }).then((res: any) => {
    if (res.items && res.items.length > 0) {
      const p = res.items[0]
      const existing = recycleItems.value.find(i => i.id === p.id)
      if (existing) {
        existing.quantity++
      } else {
        recycleItems.value.push({
          id: p.id,
          name: p.name,
          price: p.selling_price || 0,
          quantity: 1
        })
      }
      showToast('添加成功: ' + p.name)
    } else {
      showToast('未找到商品: ' + decodedText)
    }
  })
}

function onScanFailure(_error: any) {}

const submitRecycle = async () => {
  try {
    await showConfirmDialog({
      title: '确认回收',
      message: `共 ${recycleItems.value.length} 类商品，合计 ¥${totalAmount.value}`,
    })
    
    const payload = {
      store_id: storeStore.currentStoreId,
      items: recycleItems.value.map(i => ({
        product_id: i.id,
        recycle_price: i.price,
        quantity: i.quantity
      }))
    }
    
    await recycleApi.createBatch(payload)
    showToast({ type: 'success', message: '回收成功' })
    recycleItems.value = []
  } catch (err) {
    if (err !== 'cancel') console.error(err)
  }
}

onMounted(() => {
  scanner = new Html5QrcodeScanner(
    "recycle-reader",
    { fps: 10, qrbox: { width: 250, height: 150 } },
    false
  );
})

onUnmounted(() => {
  if (scanner) scanner.clear().catch(console.error)
})
</script>

<style scoped>
.scan-section {
  background: #fff;
  padding-bottom: 5px;
}
.list-section {
  margin-bottom: 120px; /* 增加边距，防止被底部操作栏和导航栏同时遮挡 */
}
.footer-action {
  position: fixed;
  bottom: 50px; /* 位于底部导航栏之上 */
  left: 0;
  right: 0;
  height: 60px;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  padding-bottom: var(--van-safe-area-bottom);
  box-shadow: 0 -2px 10px rgba(0,0,0,0.05);
  z-index: 10;
}
.total {
  color: #ee0a24;
  font-weight: bold;
  font-size: 18px;
}
.delete-button {
  height: 100%;
}
</style>

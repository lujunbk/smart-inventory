<template>
  <div class="price-scan">
    <div class="scan-container van-hairline--surround">
      <div id="price-reader" style="width: 100%; min-height: 250px;"></div>
    </div>

    <van-cell-group inset style="margin-top: 16px;" v-if="product">
      <van-cell title="商品名称" :value="product.name" />
      <van-cell title="商品编号" :value="product.code" />
      <van-cell title="参考价格">
        <template #value>
          <span class="price-tag">¥{{ product.store_selling_price || product.selling_price }}</span>
        </template>
      </van-cell>
    </van-cell-group>

    <div style="padding: 16px;">
      <van-button type="primary" block @click="startScan">
        {{ scanning ? '正在扫描...' : '开始扫码' }}
      </van-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { Html5QrcodeScanner } from "html5-qrcode"
import { productApi } from '@/api'
import { showToast } from 'vant'
import { useStoreStore } from '@/stores/store'

const storeStore = useStoreStore()
const scanning = ref(false)
const product = ref<any>(null)
let scanner: any = null

const startScan = () => {
  if (scanning.value) return
  scanning.value = true
  
  if (scanner) {
    scanner.render(onScanSuccess, onScanFailure)
  }
}

function onScanSuccess(decodedText: string, _decodedResult: any) {
  scanning.value = false
  // 这里暂时用 search 模拟，后续需要精准的 code 匹配接口
  productApi.getList({ 
    search: decodedText,
    store_id: storeStore.currentStoreId
  }).then((res: any) => {
    if (res.items && res.items.length > 0) {
      product.value = res.items[0]
      showToast('识别成功: ' + product.value.name)
    } else {
      showToast('未找到匹配商品')
    }
  })
}

function onScanFailure(_error: any) {
  // 扫描中产生的频繁错误通常无需处理
}

onMounted(() => {
  scanner = new Html5QrcodeScanner(
    "price-reader",
    { fps: 10, qrbox: { width: 250, height: 150 } },
    /* verbose= */ false
  );
})

onUnmounted(() => {
  if (scanner) {
    scanner.clear().catch((error: any) => {
      console.error("Failed to clear html5QrcodeScanner. ", error);
    });
  }
})
</script>

<style scoped>
.scan-container {
  overflow: hidden;
  border-radius: 8px;
  background: #000;
}
.price-tag {
  color: #ee0a24;
  font-weight: bold;
  font-size: 18px;
}
</style>

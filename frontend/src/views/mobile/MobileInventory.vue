<template>
  <div class="mobile-inventory">
    <!-- 搜索栏 -->
    <van-sticky>
      <van-search
        v-model="searchQuery"
        placeholder="搜索商品名称/编号/别名"
        @search="onSearch"
        @clear="onClear"
      />
    </van-sticky>

    <!-- 列表区域 -->
    <van-pull-refresh v-model="refreshing" @refresh="onRefresh">
      <van-list
        v-model:loading="loading"
        :finished="finished"
        finished-text="没有更多了"
        @load="onLoad"
      >
        <van-cell-group inset v-for="item in inventoryList" :key="item.id" class="inventory-card">
          <van-cell :title="item.name" :label="'编号: ' + item.code">
            <template #value>
              <div class="stock-info">
                <span class="stock-label">库存:</span>
                <span :class="['stock-value', item.stock_quantity <= 5 ? 'low-stock' : '']">
                  {{ item.stock_quantity }}
                </span>
              </div>
            </template>
          </van-cell>
          <van-cell title="当前售价" :value="'¥' + (item.store_selling_price || item.selling_price || '--')" />
          <div class="card-footer">
            <van-button size="small" type="primary" plain round icon="edit" @click="openAdjust(item)">
              调整库存
            </van-button>
          </div>
        </van-cell-group>
      </van-list>
    </van-pull-refresh>

    <!-- 调整弹出层 -->
    <van-popup v-model:show="adjustVisible" position="bottom" round class="adjust-popup">
      <div class="popup-wrapper">
        <div class="popup-header">
          <h3>库存调整 - {{ currentItem?.name }}</h3>
        </div>
        <van-divider style="margin: 0" />
        <div class="popup-content">
          <van-form @submit="onSubmit">
            <van-cell-group inset>
              <van-field name="adjust_type" label="调整类型">
                <template #input>
                  <van-radio-group v-model="adjustForm.adjust_type" direction="horizontal">
                    <van-radio name="add">增加</van-radio>
                    <van-radio name="subtract">减少</van-radio>
                    <van-radio name="set">设置为</van-radio>
                  </van-radio-group>
                </template>
              </van-field>

              <van-field
                v-model="adjustForm.quantity"
                type="digit"
                label="数量"
                placeholder="请输入数量"
                required
                :rules="[{ required: true, message: '请输入数量' }]"
              />

              <van-field
                v-model="adjustForm.reason"
                is-link
                readonly
                label="原因"
                placeholder="选择原因"
                @click="showReasonPicker = true"
                required
                :rules="[{ required: true, message: '请选择原因' }]"
              />

              <van-field
                v-if="needPrice"
                v-model="adjustForm.price"
                type="number"
                :label="adjustForm.reason === '进货' ? '进货价' : '销售价'"
                placeholder="请输入单价"
              />

              <van-field
                v-model="adjustForm.note"
                rows="2"
                autosize
                label="备注"
                type="textarea"
                placeholder="请输入备注"
              />
            </van-cell-group>

            <div style="margin: 16px;">
              <van-button round block type="primary" native-type="submit" :loading="submitLoading">
                提交调整
              </van-button>
            </div>
          </van-form>
        </div>
      </div>
    </van-popup>

    <!-- 原因选择器 -->
    <van-popup v-model:show="showReasonPicker" position="bottom" round>
      <van-picker
        :columns="currentReasonColumns"
        @confirm="onConfirmReason"
        @cancel="showReasonPicker = false"
      />
    </van-popup>

    <!-- 空状态 -->
    <van-empty v-if="finished && inventoryList.length === 0" description="未搜索到相关库存商品" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch } from 'vue'
import { productApi, inventoryApi } from '@/api'
import { useStoreStore } from '@/stores/store'
import { showToast, showSuccessToast, showFailToast } from 'vant'

const storeStore = useStoreStore()
const inventoryList = ref<any[]>([])
const loading = ref(false)
const finished = ref(false)
const refreshing = ref(false)
const page = ref(1)
const searchQuery = ref('')

// 调整相关
const adjustVisible = ref(false)
const currentItem = ref<any>(null)
const submitLoading = ref(false)
const showReasonPicker = ref(false)

const adjustForm = reactive({
  adjust_type: 'add' as 'add' | 'subtract' | 'set',
  quantity: undefined as number | undefined,
  reason: '',
  price: undefined as number | undefined,
  note: ''
})

const reasonOptionsMap: Record<string, string[]> = {
  add: ['进货', '盘盈', '赠送', '其他'],
  subtract: ['销售', '盘亏', '损耗', '其他'],
  set: ['盘点校准', '其他']
}

const currentReasonColumns = computed(() => {
  return reasonOptionsMap[adjustForm.adjust_type].map(text => ({ text, value: text }))
})

const needPrice = computed(() => {
  return (adjustForm.adjust_type === 'add' && adjustForm.reason === '进货') || 
         (adjustForm.adjust_type === 'subtract' && adjustForm.reason === '销售')
})

watch(() => adjustForm.adjust_type, () => {
  adjustForm.reason = ''
  adjustForm.price = undefined
})

const openAdjust = (item: any) => {
  currentItem.value = item
  adjustForm.adjust_type = 'add'
  adjustForm.quantity = undefined
  adjustForm.reason = ''
  adjustForm.price = undefined
  adjustForm.note = ''
  adjustVisible.value = true
}

const onConfirmReason = ({ selectedOptions }: any) => {
  adjustForm.reason = selectedOptions[0].text
  showReasonPicker.value = false
}

const onSubmit = async () => {
  if (!currentItem.value) return
  
  submitLoading.value = true
  try {
    await inventoryApi.adjust({
      product_id: currentItem.value.id,
      store_id: storeStore.currentStoreId,
      ...adjustForm,
      quantity: Number(adjustForm.quantity),
      price: adjustForm.price ? Number(adjustForm.price) : undefined
    })
    
    showSuccessToast('调整成功')
    adjustVisible.value = false
    onRefresh() // 刷新列表
  } catch (err: any) {
    showFailToast(err.response?.data?.detail || '调整失败')
  } finally {
    submitLoading.value = false
  }
}

const onLoad = async () => {
  if (refreshing.value) {
    inventoryList.value = []
    refreshing.value = false
    page.value = 1
  }

  loading.value = true
  try {
    const res: any = await productApi.getList({
      page: page.value,
      page_size: 20,
      search: searchQuery.value,
      store_id: storeStore.currentStoreId
    })
    
    inventoryList.value.push(...res.items)
    loading.value = false
    
    if (inventoryList.value.length >= res.total) {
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

const onSearch = () => {
  refreshing.value = true
  onRefresh()
}

const onClear = () => {
  searchQuery.value = ''
  onSearch()
}
</script>

<style scoped>
.mobile-inventory {
  background-color: #f7f8fa;
  min-height: calc(100vh - 100px);
}
.inventory-card {
  margin-top: 12px;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}
.stock-info {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}
.stock-label {
  font-size: 12px;
  color: #969799;
}
.stock-value {
  font-size: 16px;
  font-weight: bold;
  color: #323233;
}
.low-stock {
  color: #ee0a24;
}
.card-footer {
  padding: 10px 16px;
  display: flex;
  justify-content: flex-end;
  background-color: #fff;
}
.adjust-popup {
  height: 70%;
}
.popup-wrapper {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.popup-header {
  padding: 16px;
  text-align: center;
  flex-shrink: 0;
}
.popup-header h3 {
  margin: 0;
  font-size: 18px;
}
.popup-content {
  flex: 1;
  overflow-y: auto;
  padding: 16px 0;
}
</style>

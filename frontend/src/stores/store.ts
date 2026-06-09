import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { storeApi } from '@/api'

export const useStoreStore = defineStore('store', () => {
    const stores = ref<any[]>([])
    const currentStoreId = ref<number | null>(
        localStorage.getItem('currentStoreId')
            ? parseInt(localStorage.getItem('currentStoreId')!)
            : null
    )
    const loading = ref(false)

    const currentStore = computed(() => {
        if (!currentStoreId.value) return null
        return stores.value.find(s => s.id === currentStoreId.value) || null
    })

    const fetchStores = async () => {
        loading.value = true
        try {
            const data: any = await storeApi.getList()
            stores.value = data

            // 校验当前选中的门店是否在可访问列表中
            if (currentStoreId.value && !stores.value.find(s => s.id === currentStoreId.value)) {
                currentStoreId.value = null
                localStorage.removeItem('currentStoreId')
            }

            // 如果没有选择门店，且有门店列表，默认选第一个（通常是总店/默认店）
            if (!currentStoreId.value && stores.value.length > 0) {
                const defaultStore = stores.value.find(s => s.is_default) || stores.value[0]
                setCurrentStore(defaultStore.id)
            }
        } finally {
            loading.value = false
        }
    }

    const setCurrentStore = (id: number) => {
        currentStoreId.value = id
        localStorage.setItem('currentStoreId', id.toString())
    }

    return {
        stores,
        currentStoreId,
        currentStore,
        loading,
        fetchStores,
        setCurrentStore
    }
})

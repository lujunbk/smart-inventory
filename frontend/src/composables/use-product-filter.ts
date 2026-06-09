/**
 * 商品搜索过滤组合函数
 * 支持按名称、编号、别名多字段模糊匹配
 */
import { ref, computed, type Ref } from 'vue'

interface ProductLike {
    id: number
    code: string
    name: string
    alias?: string | null
    [key: string]: any
}

/**
 * 提供商品多字段搜索功能（名称/编号/别名）
 * @param products 商品列表的响应式引用
 * @returns searchQuery, filteredProducts, handleFilter, handleVisibleChange
 */
export function useProductFilter<T extends ProductLike>(products: Ref<T[]>) {
    const searchQuery = ref('')

    const filteredProducts = computed(() => {
        const keyword = searchQuery.value.toLowerCase()
        if (!keyword) return products.value
        return products.value.filter(p =>
            p.name.toLowerCase().includes(keyword) ||
            p.code.toLowerCase().includes(keyword) ||
            (p.alias?.toLowerCase().includes(keyword) ?? false)
        )
    })

    /**
     * 绑定到 el-select 的 filter-method
     * Element Plus 调用此方法时传入用户输入的字符串
     */
    function handleFilter(query: string) {
        searchQuery.value = query
    }

    /**
     * 绑定到 el-select 的 visible-change 事件
     * 下拉框关闭时清空搜索词，确保下次打开时显示全部选项
     */
    function handleVisibleChange(visible: boolean) {
        if (!visible) {
            searchQuery.value = ''
        }
    }

    /**
     * 生成商品显示标签
     * 有别名时：名称(别名) 编号
     * 无别名时：名称 (编号)
     */
    function getProductLabel(product: T, suffix?: string): string {
        const base = product.alias
            ? `${product.name}(${product.alias}) ${product.code}`
            : `${product.name} (${product.code})`
        return suffix ? `${base} ${suffix}` : base
    }

    return {
        searchQuery,
        filteredProducts,
        handleFilter,
        handleVisibleChange,
        getProductLabel
    }
}

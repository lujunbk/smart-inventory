import axios from 'axios'
import type { AxiosInstance, AxiosResponse } from 'axios'
import { ElMessage } from 'element-plus'

// 创建 axios 实例
const request: AxiosInstance = axios.create({
    baseURL: '/api',
    timeout: 60000,
    headers: {
        'Content-Type': 'application/json'
    }
})

// 请求拦截器
request.interceptors.request.use(
    (config) => {
        const token = localStorage.getItem('token')
        if (token) {
            config.headers.Authorization = `Bearer ${token}`
        }
        return config
    },
    (error) => {
        return Promise.reject(error)
    }
)

// 响应拦截器
request.interceptors.response.use(
    (response: AxiosResponse) => {
        return response.data
    },
    (error) => {
        if (error.response) {
            const { status, data } = error.response

            if (status === 401) {
                localStorage.removeItem('token')
                localStorage.removeItem('user')
                window.location.href = '/login'
                ElMessage.error('登录已过期，请重新登录')
            } else if (status === 403) {
                ElMessage.error(data.detail || '没有权限执行此操作')
            } else if (status === 404) {
                ElMessage.error('请求的资源不存在')
            } else if (status === 400) {
                ElMessage.error(data.detail || '请求参数错误')
            } else {
                ElMessage.error(data.detail || '服务器错误')
            }
        } else {
            ElMessage.error('网络错误，请检查网络连接')
        }
        return Promise.reject(error)
    }
)

export default request

// API 接口定义
export const authApi = {
    login: (data: { username: string; password: string }) =>
        request.post('/auth/login', data),
    register: (data: { username: string; password: string }) =>
        request.post('/auth/register', data),
    getMe: () => request.get('/auth/me'),
    getUsers: () => request.get('/auth/users'),
    updateUser: (id: number, data: any) => request.put(`/auth/users/${id}`, data)
}

export const productApi = {
    getList: (params?: any) => request.get('/products', { params }),
    getById: (id: number, params?: any) => request.get(`/products/${id}`, { params }),
    create: (data: any, params?: any) => request.post('/products', data, { params }),
    update: (id: number, data: any) => request.put(`/products/${id}`, data),
    delete: (id: number) => request.delete(`/products/${id}`),
    getStats: (id: number, params?: any) => request.get(`/products/${id}/stats`, { params }),
    import: (file: File, storeId?: number | null) => {
        const formData = new FormData()
        formData.append('file', file)
        const params = storeId ? { store_id: storeId } : {}
        return request.post('/products/import', formData, {
            params,
            headers: { 'Content-Type': 'multipart/form-data' }
        })
    }
}

export const categoryApi = {
    getList: (params?: { parent_id?: number; store_id?: number | null }) =>
        request.get('/categories', { params }),
    create: (data: any) => request.post('/categories', data),
    update: (id: number, data: any) => request.patch(`/categories/${id}`, data),
    delete: (id: number) => request.delete(`/categories/${id}`)
}

export const purchaseApi = {
    getList: (params?: any) => request.get('/purchases', { params }),
    getOrders: (params?: any) => request.get('/purchases/orders', { params }),
    getOrderDetail: (orderId: string) => request.get(`/purchases/orders/${orderId}`),
    confirmOrder: (orderId: string) => request.post(`/purchases/orders/${orderId}/confirm`),
    cancelOrder: (orderId: string) => request.post(`/purchases/orders/${orderId}/cancel`),
    updateOrder: (orderId: string, data: any) => request.patch(`/purchases/orders/${orderId}`, data),
    getStats: (params?: { year?: number; status?: string; store_id?: number | null }) => request.get('/purchases/stats', { params }),
    create: (data: any) => request.post('/purchases', data),
    createBatch: (data: { items: Array<{ product_id: number; purchase_price: number; quantity: number }>; status?: string; store_id?: number | null; note?: string }) =>
        request.post('/purchases/batch', data),
    import: (file: File) => {
        const formData = new FormData()
        formData.append('file', file)
        return request.post('/purchases/import', formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        })
    },
    parseFile: (file: File) => {
        const formData = new FormData()
        formData.append('file', file)
        return request.post('/purchases/parse-file', formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        })
    },
    getLastPrice: (productId: number, params?: any) => {
        return request.get(`/purchases/last-price/${productId}`, { params })
    },
    parseOrderHtml: (file: File) => {
        const formData = new FormData()
        formData.append('file', file)
        return request.post('/purchases/parse-order-html', formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        })
    },
    parseSwapHtml: (file: File) => {
        const formData = new FormData()
        formData.append('file', file)
        return request.post('/purchases/parse-swap-html', formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        })
    },
    parseOrderText: (data: { html: string }) => {
        return request.post('/purchases/parse-order-text', data)
    }
}

export const recycleApi = {
    getList: (params?: any) => request.get('/recycles', { params }),
    getOrders: (params?: any) => request.get('/recycles/orders', { params }),
    getOrderDetail: (orderId: string) => request.get(`/recycles/orders/${orderId}`),
    create: (data: any) => request.post('/recycles', data),
    createBatch: (data: { items: Array<{ product_id: number; recycle_price: number; quantity: number }>; store_id?: number | null; note?: string }) =>
        request.post('/recycles/batch', data),
    updateOrder: (orderId: string, data: { items: Array<{ product_id: number; recycle_price: number; quantity: number }>; store_id?: number | null; note?: string }) =>
        request.put(`/recycles/orders/${orderId}`, data),
    getStats: (params?: { year?: number; store_id?: number | null }) => request.get('/recycles/stats', { params })
}

export const inventoryApi = {
    getOverview: (params?: any) => request.get('/inventory/overview', { params }),
    getList: (params?: any) => request.get('/inventory/list', { params }),
    adjust: (data: any) => request.post('/inventory/adjust', data),
    getAdjustHistory: (params?: any) => request.get('/inventory/adjust-history', { params }),
    getReplenishList: (params?: any) => request.get('/inventory/replenish', { params }),
    getStats: (productId: number, params?: { days?: number; store_id?: number | null }) =>
        request.get(`/inventory/stats/${productId}`, { params })
}

export const priceApi = {
    getRecords: (productId: number, days?: number) =>
        request.get('/prices/records', { params: { product_id: productId, days } }),
    createRecord: (data: any) => request.post('/prices/records', data),
    createRecordBatch: (data: { items: any[]; store_id?: number | null }) => request.post('/prices/batch', data),
    getPrediction: (productId: number, params?: any) => request.get(`/prices/predict/${productId}`, { params }),
    getAllPredictions: (params?: any) => request.get('/prices/predict-all', { params }),
    parseFile: (file: File) => {
        const formData = new FormData()
        formData.append('file', file)
        return request.post('/prices/parse-file', formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
        })
    }
}

export const storeApi = {
    getList: () => request.get('/stores'),
    getById: (id: number) => request.get(`/stores/${id}`),
    create: (data: any) => request.post('/stores', data),
    update: (id: number, data: any) => request.put(`/stores/${id}`, data),
    getProductPrice: (storeId: number, productId: number) =>
        request.get(`/stores/${storeId}/products/${productId}/price`),
    setProductPrice: (storeId: number, data: any) =>
        request.post(`/stores/${storeId}/products/price`, data)
}

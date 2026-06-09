import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api'

interface User {
    id: number
    username: string
    role: string
    status: number
}

export const useUserStore = defineStore('user', () => {
    const token = ref<string | null>(localStorage.getItem('token'))
    const user = ref<User | null>(null)

    // 初始化用户信息
    const storedUser = localStorage.getItem('user')
    if (storedUser) {
        try {
            user.value = JSON.parse(storedUser)
        } catch {
            // ignore
        }
    }

    const isLoggedIn = computed(() => !!token.value)
    const isAdmin = computed(() => user.value?.role === 'admin' || user.value?.role === 'super_admin')
    const isSuperAdmin = computed(() => user.value?.role === 'super_admin')

    async function login(username: string, password: string) {
        const res: any = await authApi.login({ username, password })
        token.value = res.access_token
        user.value = res.user
        localStorage.setItem('token', res.access_token)
        localStorage.setItem('user', JSON.stringify(res.user))
        return res
    }

    function logout() {
        token.value = null
        user.value = null
        localStorage.removeItem('token')
        localStorage.removeItem('user')
    }

    async function fetchUser() {
        if (!token.value) return
        try {
            const res: any = await authApi.getMe()
            user.value = res
            localStorage.setItem('user', JSON.stringify(res))
        } catch {
            logout()
        }
    }

    return {
        token,
        user,
        isLoggedIn,
        isAdmin,
        isSuperAdmin,
        login,
        logout,
        fetchUser
    }
})

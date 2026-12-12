import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { setToken, getToken, authAPI } from '@/api'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)       // { user_id, username, country_id, country_name, alignment, balance, rank_tier, rank_score }
  const loading = ref(false)
  const error = ref('')

  const isLoggedIn = computed(() => !!user.value && !!getToken())

  async function login(username, password) {
    loading.value = true; error.value = ''
    try {
      const { data } = await authAPI.login(username, password)
      setToken(data.token)
      user.value = data
      await syncProfile()
      return true
    } catch (e) {
      error.value = e.response?.data?.error || '登录失败'
      return false
    } finally { loading.value = false }
  }

  async function syncProfile() {
    try {
      const { data } = await authAPI.sync()
      if (data) Object.assign(user.value || (user.value = {}), data)
    } catch { /* TODO: backend — sync 未完成时静默跳过 */ }
  }

  function logout() {
    setToken('')
    user.value = null
  }

  return { user, loading, error, isLoggedIn, login, syncProfile, logout }
})

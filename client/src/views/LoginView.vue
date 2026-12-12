<template>
  <div class="flex items-center justify-center w-full h-full bg-gradient-to-br from-[#0a0e17] via-[#111827] to-[#1a2332]">
    <div class="panel w-[400px] flex flex-col gap-6">
      <!-- Logo -->
      <div class="text-center">
        <h1 class="text-2xl font-bold text-[#e2e8f0] tracking-widest">2039：军科时代</h1>
        <p class="text-sm text-[#64748b] mt-1">国际政治力量卡牌对战</p>
      </div>

      <!-- Form -->
      <form @submit.prevent="handleLogin" class="flex flex-col gap-3">
        <div>
          <label class="text-xs text-[#94a3b8] block mb-1">主站用户名</label>
          <input v-model="username" class="input-dark" placeholder="输入主站用户名" autofocus />
        </div>
        <div>
          <label class="text-xs text-[#94a3b8] block mb-1">密码</label>
          <input v-model="password" type="password" class="input-dark" placeholder="输入密码" />
        </div>
        <div v-if="authStore.error" class="text-red-400 text-xs">{{ authStore.error }}</div>
        <button type="submit" class="btn btn-primary w-full mt-2" :disabled="authStore.loading">
          {{ authStore.loading ? '登录中...' : '连接主站' }}
        </button>
      </form>

      <div class="text-xs text-[#475569] text-center">
        M4 Demo · 纯前端模拟战斗
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()
const username = ref('player1')
const password = ref('demo123')

async function handleLogin() {
  const ok = await authStore.login(username.value, password.value)
  if (ok) router.push('/lobby')
}
</script>

<template>
  <div class="flex flex-col w-full h-full">
    <header class="flex items-center justify-between px-6 py-3 border-b border-[#2d3a4a] bg-[#111827] shrink-0">
      <div class="flex items-center gap-4">
        <button @click="cancel" class="btn btn-ghost text-sm">← 大厅</button>
        <h2 class="text-lg font-bold">寻找对手</h2>
      </div>
      <span class="text-xs text-[#94a3b8]">队列 {{ queueSize }} 人</span>
    </header>

    <main class="flex-1 flex items-center justify-center">
      <div class="flex flex-col items-center gap-6">
        <!-- Waiting -->
        <template v-if="state === 'searching'">
          <div class="relative w-24 h-24">
            <div class="absolute inset-0 border-4 border-[#2d3a4a] border-t-blue-500 rounded-full animate-spin"></div>
            <div class="absolute inset-3 bg-[#111827] rounded-full flex items-center justify-center">
              <span class="text-xl font-bold">{{ elapsed }}</span>
            </div>
          </div>
          <p class="text-sm text-[#94a3b8]">搜索对手中... 段位差≤200</p>
          <p class="text-xs text-[#64748b]">{{ alignment }} 阵营优先</p>
        </template>

        <!-- Matched -->
        <template v-else-if="state === 'matched'">
          <div class="panel flex flex-col items-center gap-4 w-[400px]">
            <div class="text-lg text-green-400 font-bold">✓ 找到对手！</div>
            <div class="flex items-center gap-8">
              <div class="flex flex-col items-center gap-2">
                <div class="w-16 h-16 bg-blue-600/20 border border-blue-500 rounded-full flex items-center justify-center text-lg font-bold">
                  {{ user?.username?.charAt(0) || '你' }}
                </div>
                <span class="text-sm">{{ user?.username || '你' }}</span>
              </div>
              <span class="text-2xl font-bold text-[#64748b]">VS</span>
              <div class="flex flex-col items-center gap-2">
                <div class="w-16 h-16 bg-red-600/20 border border-red-500 rounded-full flex items-center justify-center text-lg font-bold">
                  {{ opponentInitial || '?' }}
                </div>
                <span class="text-sm">{{ opponentName || '对手' }}</span>
              </div>
            </div>
            <button @click="enterBattle" class="btn btn-danger px-8 py-3 text-lg">
              进入对战 →
            </button>
          </div>
        </template>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useGameStore } from '@/stores/game'

const router = useRouter()
const authStore = useAuthStore()
const gameStore = useGameStore()

const user = computed(() => authStore.user)
const alignment = computed(() => user.value?.alignment || 'neutral')
const state = ref('searching')
const elapsed = ref(0)
const queueSize = ref(1)
const opponentName = ref('')
const opponentInitial = ref('?')
let timer = null

onMounted(async () => {
  if (!authStore.isLoggedIn) return router.push('/')
  try { const r = await gameStore.enterQueue(); queueSize.value = r?.queue_size || 1 } catch { /* mock */ }
  state.value = 'searching'
  timer = setInterval(tick, 1000)
})

onUnmounted(() => clearInterval(timer))

async function tick() {
  elapsed.value++
  try {
    const r = await gameStore.pollMatch()
    queueSize.value = r.queue_size || queueSize.value
    if (r.status === 'matched') {
      clearInterval(timer)
      state.value = 'matched'
      opponentName.value = r.opponent_name || '对手'
      opponentInitial.value = (r.opponent_name || '对').charAt(0)
      // Mock: 3s 后自动匹配
    }
  } catch {
    // TODO: backend — Mock 三秒自动匹配
    if (elapsed.value >= 3 && state.value === 'searching') {
      clearInterval(timer)
      state.value = 'matched'
      opponentName.value = 'AI对手'
      opponentInitial.value = 'A'
    }
  }
}

function enterBattle() {
  const matchId = gameStore.matchState?.match_id || Date.now()
  router.push(`/battle/${matchId}`)
}

function cancel() {
  clearInterval(timer)
  gameStore.leaveQueue()
  router.push('/lobby')
}
</script>

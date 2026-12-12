<template>
  <div class="flex flex-col w-full h-full">
    <!-- Top Bar -->
    <header class="flex items-center justify-between px-6 py-3 border-b border-[#2d3a4a] bg-[#111827] shrink-0">
      <div class="flex items-center gap-4">
        <h2 class="text-lg font-bold tracking-wide">2039</h2>
        <span v-if="user" class="text-xs text-[#94a3b8]">
          {{ user.country_name || '未知国家' }} · {{ user.alignment || '中立' }}
        </span>
      </div>
      <div class="flex items-center gap-4 text-sm">
        <div class="flex items-center gap-2">
          <span class="text-[#64748b]">余额</span>
          <span class="text-[#eab308] font-bold">{{ formatBalance(user?.balance || 100_000_000_000) }}</span>
        </div>
        <div class="flex items-center gap-2">
          <span class="text-[#64748b]">段位</span>
          <span class="text-[#22c55e]">{{ user?.rank_tier || '-' }} · {{ user?.rank_score || '-' }}</span>
        </div>
        <button @click="handleLogout" class="btn btn-ghost text-xs px-3 py-1">登出</button>
      </div>
    </header>

    <!-- Body -->
    <main class="flex-1 flex items-center justify-center gap-8 px-6">
      <!-- Left: Quick Actions -->
      <div class="flex flex-col gap-4 w-[340px]">
        <button @click="$router.push('/shop')" class="btn btn-primary py-6 text-lg tracking-wider">
          🛒 卡包商城
        </button>
        <button @click="$router.push('/collection')" class="btn btn-ghost py-4">
          📦 卡牌库
        </button>
        <button @click="$router.push('/deck')" class="btn btn-ghost py-4">
          ⚔️ 牌组编辑
        </button>
      </div>

      <!-- Center: Match -->
      <div class="flex flex-col items-center gap-4 w-[340px]">
        <div class="panel w-full flex flex-col items-center gap-4">
          <div class="text-lg font-bold tracking-wide">开始对战</div>
          <button @click="startMatch" class="btn btn-danger py-6 text-xl w-full tracking-widest">
            ⚡ 匹配对手
          </button>
          <p class="text-xs text-[#64748b] text-center">同阵营优先 · 段位差≤200 · 8回合对决</p>
        </div>
      </div>

      <!-- Right: Leaderboard Preview -->
      <div class="flex flex-col gap-3 w-[340px]">
        <div class="panel flex-1 overflow-auto">
          <h3 class="text-sm font-bold mb-2">🏆 排行榜</h3>
          <div class="flex flex-col gap-1 text-xs">
            <div v-for="(r, i) in board" :key="i"
              class="flex items-center justify-between py-1 border-b border-[#1e293b] last:border-0">
              <div class="flex items-center gap-2">
                <span class="text-[#64748b] w-5">{{ i + 1 }}</span>
                <span :style="{ color: r.color_hex || '#94a3b8' }">{{ r.nickname }}</span>
                <span class="text-[#64748b]">{{ r.country_name }}</span>
              </div>
              <span class="text-[#22c55e]">{{ r.rank_score }}</span>
            </div>
            <div v-if="!board.length" class="text-[#475569] text-center py-4">暂无数据</div>
          </div>
        </div>
        <button @click="$router.push('/leaderboard')" class="btn btn-ghost text-xs py-2">
          查看全部
        </button>
      </div>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useGameStore } from '@/stores/game'
import { formatBalance } from '@/composables/format'

const router = useRouter()
const authStore = useAuthStore()
const gameStore = useGameStore()
const user = computed(() => authStore.user)
const board = ref([])

onMounted(async () => {
  if (!authStore.isLoggedIn) return router.push('/')
  const data = await gameStore.fetchLeaderboard('', 10)
  board.value = data?.slice(0, 10) || []
  gameStore.fetchCards()
  gameStore.fetchDeck()
})

function startMatch() { router.push('/match') }
function handleLogout() { authStore.logout(); router.push('/') }
</script>

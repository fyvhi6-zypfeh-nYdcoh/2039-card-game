<template>
  <div class="flex flex-col w-full h-full">
    <header class="flex items-center justify-between px-6 py-3 border-b border-[#2d3a4a] bg-[#111827] shrink-0">
      <h2 class="text-lg font-bold">战斗结算</h2>
      <div class="flex gap-2">
        <button @click="$router.push('/lobby')" class="btn btn-ghost text-sm">返回大厅</button>
        <button @click="$router.push('/match')" class="btn btn-danger text-sm">再来一局</button>
      </div>
    </header>

    <main class="flex-1 flex items-center justify-center">
      <div class="panel w-[500px] flex flex-col items-center gap-6">
        <!-- Result Emoji -->
        <div class="text-5xl">{{ isWin ? '🎉' : '💀' }}</div>
        <div :class="['text-3xl font-bold', isWin ? 'text-green-400' : 'text-red-400']">
          {{ isWin ? '胜利！' : isLoss ? '战败' : '平局' }}
        </div>

        <!-- Score -->
        <div class="flex gap-6 text-lg">
          <div class="flex flex-col items-center">
            <span class="text-xs text-[#94a3b8]">我方胜道</span>
            <span class="text-blue-400 font-bold text-2xl">{{ playerWins }}</span>
          </div>
          <div class="text-2xl text-[#64748b] self-center">:</div>
          <div class="flex flex-col items-center">
            <span class="text-xs text-[#94a3b8]">敌方胜道</span>
            <span class="text-red-400 font-bold text-2xl">{{ oppWins }}</span>
          </div>
        </div>

        <!-- Rewards -->
        <div class="flex gap-4 w-full">
          <div class="flex-1 panel flex flex-col items-center gap-1">
            <span class="text-xs text-[#94a3b8]">段位变化</span>
            <span :class="['text-lg font-bold', rankDelta >= 0 ? 'text-green-400' : 'text-red-400']">
              {{ rankDelta >= 0 ? '+' : '' }}{{ rankDelta }}
            </span>
            <span class="text-xs text-[#64748b]">{{ tierLabel(currentTier) }} · {{ currentScore }}</span>
          </div>
          <div class="flex-1 panel flex flex-col items-center gap-1">
            <span class="text-xs text-[#94a3b8]">胜场奖励</span>
            <span class="text-lg font-bold text-[#eab308]">{{ formatBalance(reward) }}</span>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useGameStore } from '@/stores/game'
import { formatBalance, tierLabel } from '@/composables/format'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const gameStore = useGameStore()

const isWin = ref(false)
const isLoss = ref(false)
const playerWins = ref(3)
const oppWins = ref(2)
const rankDelta = ref(30)
const currentTier = ref(3)
const currentScore = ref(1200)
const reward = ref(80_000)

onMounted(() => {
  const r = gameStore.result
  if (r) {
    isWin.value = r.your_new_rank?.delta > 0
    isLoss.value = r.your_new_rank?.delta < 0
    currentTier.value = r.your_new_rank?.tier || currentTier.value
    currentScore.value = r.your_new_rank?.score || currentScore.value
    rankDelta.value = r.your_new_rank?.delta || rankDelta.value
    reward.value = r.reward_wuhei || reward.value
  }
  // Update user
  if (authStore.user) {
    if (rankDelta.value > 0) authStore.user.rank_score = currentScore.value
  }
})
</script>

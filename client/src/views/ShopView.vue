<template>
  <div class="flex flex-col w-full h-full">
    <header class="flex items-center justify-between px-6 py-3 border-b border-[#2d3a4a] bg-[#111827] shrink-0">
      <div class="flex items-center gap-4">
        <button @click="$router.push('/lobby')" class="btn btn-ghost text-sm">← 大厅</button>
        <h2 class="text-lg font-bold">卡包商城</h2>
      </div>
      <span class="text-sm text-[#eab308]">余额 {{ formatBalance(balance) }} 无黑元</span>
    </header>

    <main class="flex-1 flex flex-col gap-4 p-6 overflow-auto">
      <!-- Tier 选择 -->
      <div class="flex gap-3 flex-wrap">
        <button v-for="t in tiers" :key="t.level"
          @click="selectedTier = t.level"
          :class="[ 'btn px-6 py-3', selectedTier === t.level ? 'btn-primary' : 'btn-ghost' ]">
          <div class="flex flex-col items-center">
            <span class="text-lg font-bold">L{{ t.level }}</span>
            <span class="text-xs">{{ tierNames[t.level] }}</span>
            <span class="text-[10px] text-[#94a3b8]">{{ formatBalance(t.cost) }} 元</span>
          </div>
        </button>
      </div>

      <!-- 详情 -->
      <div class="panel flex gap-6">
        <div class="w-48 shrink-0">
          <div class="bg-[#1a2332] rounded-lg p-4 flex items-center justify-center h-32 border border-[#2d3a4a]">
            <span class="text-4xl font-bold text-[#3b82f6]">L{{ selectedTier }}</span>
          </div>
        </div>
        <div class="flex flex-col justify-between flex-1">
          <div>
            <h3 class="font-bold">{{ tierNames[selectedTier] }}卡包</h3>
            <p class="text-sm text-[#94a3b8] mt-1">含 5 张 {{ tierNames[selectedTier] }} 随机卡牌</p>
            <p class="text-xs text-[#64748b] mt-1">ATK {{ selectedTier * 12 }} · HP {{ selectedTier * 8 }}</p>
          </div>
          <div class="flex gap-3 items-center mt-3">
            <span class="text-[#eab308] font-bold">{{ formatBalance(selectedCost) }} 无黑元 / 包</span>
            <button @click="doBuy" :disabled="selectedCost > balance || loading"
              class="btn btn-primary">
              {{ loading ? '拆包中...' : '购买一包' }}
            </button>
          </div>
        </div>
      </div>

      <!-- 最新拆包结果 -->
      <div v-if="lastResult.length" class="panel">
        <h3 class="text-sm font-bold mb-2">最近拆包</h3>
        <div class="flex gap-2 flex-wrap">
          <div v-for="c in lastResult" :key="c.id || c.card_id"
            class="card-preview flex flex-col items-center justify-center text-[10px] gap-1">
            <span class="text-xs font-bold">{{ c.name || c.card_name || '?' }}</span>
            <span class="text-[#94a3b8]">L{{ c.level }}</span>
            <span class="text-blue-400">ATK {{ c.atk || c.level * 12 }}</span>
            <span class="text-green-400">HP {{ c.hp || c.level * 8 }}</span>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useGameStore } from '@/stores/game'
import { formatBalance } from '@/composables/format'

const router = useRouter()
const authStore = useAuthStore()
const gameStore = useGameStore()

const balance = computed(() => authStore.user?.balance || 100_000_000_000)
const selectedTier = ref(1)
const loading = ref(false)
const lastResult = ref([])

const tierNames = { 1: '新兵', 2: '士官', 3: '尉官', 4: '校官', 5: '将官', 6: '大将', 7: '元帅', 8: '大元帅' }
const tierCosts = { 1: 500_000, 2: 1_500_000, 3: 5_000_000, 4: 15_000_000, 5: 35_000_000, 6: 60_000_000, 7: 100_000_000, 8: 200_000_000 }

const tiers = Array.from({ length: 8 }, (_, i) => ({
  level: i + 1,
  cost: tierCosts[i + 1],
}))

const selectedCost = computed(() => tierCosts[selectedTier.value])

async function doBuy() {
  loading.value = true
  try {
    const data = await gameStore.buyPack(selectedTier.value)
    lastResult.value = data.cards || data.new_cards || []
    // 更新余额
    if (data.balance !== undefined) authStore.user.balance = data.balance
  } catch (e) {
    // TODO: backend — mock 5 张模拟卡
    const mockCards = Array.from({ length: 5 }, (_, i) => ({
      id: `mock_${Date.now()}_${i}`,
      name: `${tierNames[selectedTier.value]}卡#${i + 1}`,
      level: selectedTier.value,
      atk: selectedTier.value * 12,
      hp: selectedTier.value * 8,
      category: 'infantry',
      card_id: `mock_${Date.now()}_${i}`,
    }))
    lastResult.value = mockCards
    gameStore.cards.push(...mockCards)
  } finally { loading.value = false }
}
</script>

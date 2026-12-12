<template>
  <div class="flex flex-col w-full h-full">
    <header class="flex items-center justify-between px-6 py-3 border-b border-[#2d3a4a] bg-[#111827] shrink-0">
      <div class="flex items-center gap-4">
        <button @click="$router.push('/lobby')" class="btn btn-ghost text-sm">← 大厅</button>
        <h2 class="text-lg font-bold">牌组编辑</h2>
        <span class="text-xs text-[#94a3b8]">已选 {{ deckSet.size }}/20</span>
      </div>
      <div class="flex gap-2">
        <button @click="autoFill" class="btn btn-ghost text-xs">自动填充最高 ATK</button>
        <button @click="saveDeck" class="btn btn-primary text-xs" :disabled="deckSet.size !== 20">
          保存牌组
        </button>
      </div>
    </header>

    <main class="flex-1 flex gap-4 p-4 overflow-hidden">
      <!-- 牌组预览 -->
      <div class="panel w-[480px] overflow-auto">
        <h3 class="text-sm font-bold mb-2">当前牌组</h3>
        <div v-if="deckSet.size === 0" class="text-[#475569] text-sm py-8 text-center">
          点击卡牌添加到牌组（需 20 张）
        </div>
        <div class="flex flex-wrap gap-1">
          <div v-for="card in deckCards" :key="card.id || card.card_id"
            @click="removeFromDeck(card)"
            class="card-preview w-16 h-24 flex flex-col items-center justify-center text-[9px] gap-0.5 cursor-pointer hover:border-red-400">
            <span class="font-bold">{{ card.name || '?' }}</span>
            <span class="text-[#94a3b8]">L{{ card.level }}</span>
            <span class="text-blue-400">A{{ card.atk || card.level * 12 }}</span>
          </div>
        </div>
      </div>

      <!-- 卡池 -->
      <div class="flex-1 panel overflow-auto">
        <h3 class="text-sm font-bold mb-2">卡池 ({{ availableCards.length }})</h3>
        <div v-if="availableCards.length === 0" class="text-[#475569] text-sm py-8 text-center">
          卡池为空，请先去商城购买卡包
        </div>
        <div class="flex flex-wrap gap-1">
          <div v-for="card in availableCards" :key="card.id || card.card_id"
            @click="addToDeck(card)"
            :class="['card-preview w-16 h-24 flex flex-col items-center justify-center text-[9px] gap-0.5',
              deckSet.size >= 20 ? 'cursor-not-allowed opacity-50' : '']">
            <span class="font-bold truncate w-full text-center">{{ card.name || '?' }}</span>
            <span class="text-[#94a3b8]">L{{ card.level }}</span>
            <span class="text-blue-400">A{{ card.atk || card.level * 12 }}</span>
          </div>
        </div>
      </div>
    </main>

    <div v-if="saved" class="absolute bottom-4 right-4 bg-green-600 text-white px-4 py-2 rounded-lg text-sm z-10">
      牌组已保存 ✓
    </div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useGameStore } from '@/stores/game'

const router = useRouter()
const gameStore = useGameStore()
const deckSet = ref(new Set(gameStore.deck))
const saved = ref(false)

const allCards = computed(() => gameStore.cards)

const deckCards = computed(() =>
  allCards.value.filter(c => deckSet.value.has(c.id || c.card_id))
)

const availableCards = computed(() =>
  allCards.value.filter(c => !deckSet.value.has(c.id || c.card_id))
)

function addToDeck(card) {
  if (deckSet.value.size >= 20) return
  deckSet.value.add(card.id || card.card_id)
  saved.value = false
}

function removeFromDeck(card) {
  deckSet.value.delete(card.id || card.card_id)
  saved.value = false
}

function autoFill() {
  const pool = allCards.value.filter(c => !deckSet.value.has(c.id || c.card_id))
  pool.sort((a, b) => (b.atk || b.level * 12) - (a.atk || a.level * 12))
  const need = 20 - deckSet.value.size
  for (let i = 0; i < Math.min(need, pool.length); i++) {
    deckSet.value.add(pool[i].id || pool[i].card_id)
  }
  saved.value = false
}

async function saveDeck() {
  const ids = [...deckSet.value]
  await gameStore.saveDeck(ids)
  saved.value = true
  setTimeout(() => saved.value = false, 2000)
}

onMounted(() => {
  gameStore.fetchCards()
  gameStore.fetchDeck()
  deckSet.value = new Set(gameStore.deck.map(c => c.id || c.card_id || c))
})
</script>

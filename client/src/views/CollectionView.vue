<template>
  <div class="flex flex-col w-full h-full">
    <header class="flex items-center justify-between px-6 py-3 border-b border-[#2d3a4a] bg-[#111827] shrink-0">
      <div class="flex items-center gap-4">
        <button @click="$router.push('/lobby')" class="btn btn-ghost text-sm">← 大厅</button>
        <h2 class="text-lg font-bold">卡牌库 ({{ cards.length }} 张)</h2>
      </div>
      <div class="flex gap-2">
        <select v-model="filterCat" class="input-dark w-32 text-xs py-1">
          <option value="">全部军科</option>
          <option v-for="c in CATEGORIES" :key="c" :value="c">{{ catLabel(c) }}</option>
        </select>
        <select v-model="filterLvl" class="input-dark w-20 text-xs py-1">
          <option value="">全部等级</option>
          <option v-for="l in 8" :key="l" :value="l">L{{ l }}</option>
        </select>
        <select v-model="sortBy" class="input-dark w-24 text-xs py-1">
          <option value="atk">ATK↓</option>
          <option value="level">等级↓</option>
          <option value="hp">HP↓</option>
        </select>
      </div>
    </header>

    <main class="flex-1 overflow-auto p-4">
      <div v-if="filtered.length === 0" class="text-[#475569] text-center py-20">
        暂无卡牌 · 去<a href="#/shop" class="text-blue-400 ml-1">商城</a>抽卡
      </div>
      <div class="flex flex-wrap gap-2">
        <div v-for="c in filtered" :key="c.id || c.card_id"
          class="card-preview w-20 h-28 flex flex-col items-center justify-center text-[10px] gap-0.5 select-none">
          <img :src="cardURL(c)" @error="$event.target.src = placeholderURL(c)" class="w-10 h-10 object-contain mb-0.5" />
          <span class="font-bold truncate w-full text-center">{{ c.name || c.card_name || '?' }}</span>
          <span class="text-[#94a3b8]">L{{ c.level }}</span>
          <div class="flex gap-2">
            <span class="text-blue-400">A{{ c.atk || c.level * 12 }}</span>
            <span class="text-green-400">H{{ c.hp || c.level * 8 }}</span>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useGameStore } from '@/stores/game'
import { CATEGORIES, placeholderURL, cardURL } from '@/composables/useBattleEngine'

const router = useRouter()
const gameStore = useGameStore()
const filterCat = ref('')
const filterLvl = ref('')
const sortBy = ref('atk')

const cards = computed(() => gameStore.cards)

const filtered = computed(() => {
  let arr = [...cards.value]
  if (filterCat.value) arr = arr.filter(c => (c.category || c.cat) === filterCat.value)
  if (filterLvl.value) arr = arr.filter(c => c.level == filterLvl.value)
  arr.sort((a, b) => {
    if (sortBy.value === 'atk') return (b.atk || b.level * 12) - (a.atk || a.level * 12)
    if (sortBy.value === 'hp')  return (b.hp || b.level * 8) - (a.hp || a.level * 8)
    return (b.level || 0) - (a.level || 0)
  })
  return arr
})

function catLabel(c) {
  const m = { infantry: '步兵', light_tank: '轻坦', medium_tank: '中坦', heavy_tank: '重坦',
    fighter: '战机', bomber: '轰炸', submarine: '潜艇', carrier: '航母',
    missile: '导弹', aa_gun: '防空', at_gun: '反坦', battleship: '舰炮' }
  return m[c] || c
}

onMounted(() => { if (!cards.value.length) gameStore.fetchCards() })
</script>

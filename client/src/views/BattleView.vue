<template>
  <div class="flex flex-col w-full h-full bg-[#0a0e17]">
    <!-- Top Bar -->
    <header class="flex items-center justify-between px-4 py-2 border-b border-[#2d3a4a] bg-[#111827] shrink-0">
      <div class="flex items-center gap-3">
        <span class="text-sm font-bold">回合 {{ turn }}/{{ maxTurns }}</span>
        <span class="text-xs text-[#94a3b8]">手牌 {{ myHand.length }}/{{ oppHand.length }}</span>
      </div>
      <div class="flex items-center gap-4 text-sm">
        <span class="text-blue-400">我方 {{ scores.player }} 胜</span>
        <span class="text-[#64748b]">|</span>
        <span class="text-red-400">敌方 {{ scores.opponent }} 胜</span>
      </div>
      <button @click="doSurrender" class="btn btn-ghost text-xs text-red-400 px-3 py-1">投降</button>
    </header>

    <!-- Battle Grid -->
    <main class="flex-1 flex gap-4 p-4 overflow-hidden">
      <!-- 5 Lanes -->
      <div class="flex-1 flex gap-2 justify-center items-center">
        <div v-for="(lane, i) in lanes" :key="i"
          :class="['battle-lane w-[180px] h-[320px]', laneResultClass(lane?.result)]">
          <div class="text-xs text-[#64748b] mb-1">{{ LANE_NAMES[i] }}</div>

          <!-- Opponent -->
          <div class="flex-1 flex flex-col items-center justify-center gap-1">
            <template v-if="lane?.opponent">
              <span class="text-[10px] text-red-400 font-bold">{{ lane.opponent.name || '?' }}</span>
              <span class="text-[9px] text-[#64748b]">L{{ lane.opponent.level }}·ATK{{ lane.opponent.atk || lane.opponent.level * 12 }}</span>
            </template>
            <span v-else class="text-xs text-[#475569]">?</span>
          </div>

          <!-- VS -->
          <div class="text-xs text-[#eab308] font-bold">VS</div>

          <!-- Player -->
          <div class="flex-1 flex flex-col items-center justify-center gap-1">
            <template v-if="lane?.player">
              <span class="text-[10px] text-blue-400 font-bold">{{ lane.player.name || '?' }}</span>
              <span class="text-[9px] text-[#64748b]">L{{ lane.player.level }}·ATK{{ lane.player.atk || lane.player.level * 12 }}</span>
            </template>
            <span v-else class="text-xs text-[#475569]">?</span>
          </div>

          <!-- Lane result badge -->
          <div v-if="lane?.result" :class="[ 'text-xs font-bold px-2 py-0.5 rounded mt-1',
            lane.result === 'win' ? 'bg-green-600/20 text-green-400' :
            lane.result === 'loss' ? 'bg-red-600/20 text-red-400' : 'bg-zinc-600/20 text-zinc-400' ]">
            {{ lane.result === 'win' ? '胜' : lane.result === 'loss' ? '败' : '平' }}
          </div>
        </div>
      </div>

      <!-- Right: Hand -->
      <div class="w-[280px] panel overflow-auto flex flex-col gap-3">
        <h3 class="text-sm font-bold">手牌 (选一张出牌)</h3>
        <div v-if="phase !== 'playing' && !winner" class="text-[#94a3b8] text-sm text-center py-8">
          {{ phase === 'deploy' ? '按「开始对战」出牌' : '对战中...' }}
        </div>
        <div class="flex flex-col gap-1">
          <div v-for="card in myHand" :key="card.id || card.card_id"
            @click="selectAndPlay(card)"
            :class="[ 'flex items-center gap-2 p-2 border border-[#2d3a4a] rounded-lg cursor-pointer hover:border-blue-500 transition-all',
              selectedLane >= 0 ? 'border-blue-500 bg-blue-500/10' : '' ]">
            <div class="w-10 h-10 bg-[#1a2332] rounded flex items-center justify-center text-xs font-bold">
              {{ (card.name || '?').charAt(0) }}
            </div>
            <div class="flex-1 text-xs">
              <div class="font-bold">{{ card.name || '?' }}</div>
              <div class="flex gap-2 text-[10px]">
                <span class="text-[#94a3b8]">L{{ card.level }}</span>
                <span class="text-blue-400">A{{ card.atk || card.level * 12 }}</span>
                <span class="text-green-400">H{{ card.hp || card.level * 8 }}</span>
              </div>
            </div>
          </div>
          <div v-if="myHand.length === 0 && !winner" class="text-[#475569] text-xs text-center py-4">
            手牌已用完
          </div>
        </div>
      </div>
    </main>

    <!-- Controls -->
    <footer v-if="phase === 'deploy' && !winner"
      class="px-4 py-3 border-t border-[#2d3a4a] bg-[#111827] shrink-0 flex items-center justify-center">
      <button @click="startBattle" class="btn btn-danger px-8 py-2 text-lg">
        ⚡ 开始对战
      </button>
    </footer>

    <!-- Picking Lane hint -->
    <div v-if="selectedCard" class="absolute bottom-16 left-1/2 -translate-x-1/2 bg-blue-600/90 px-4 py-2 rounded-lg text-sm z-10">
      点击上方车道选择出牌位置
    </div>

    <!-- Winner overlay -->
    <div v-if="winner" class="absolute inset-0 bg-black/60 flex items-center justify-center z-20">
      <div class="panel w-[400px] flex flex-col items-center gap-4">
        <div class="text-3xl">
          {{ winner === 'player' ? '🎉' : '💀' }}
        </div>
        <div :class="[ 'text-2xl font-bold', winner === 'player' ? 'text-green-400' : 'text-red-400' ]">
          {{ winner === 'player' ? '胜利！' : '战败' }}
        </div>
        <div class="flex gap-2 text-sm">
          <span class="text-blue-400">我方 {{ scores.player }} 胜</span>
          <span class="text-[#64748b]">:</span>
          <span class="text-red-400">敌方 {{ scores.opponent }} 胜</span>
        </div>
        <button @click="goResult" class="btn btn-primary mt-2 px-6">
          查看结算 →
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useGameStore } from '@/stores/game'
import { useBattleEngine, LANE_NAMES, laneResultClass } from '@/composables/useBattleEngine'

const route = useRoute()
const router = useRouter()
const gameStore = useGameStore()
const engine = useBattleEngine()

const { turn, maxTurns, lanes, scores, history, winner, phase, myHand, oppHand } = engine
const selectedCard = ref(null)
const selectedLane = ref(-1)

onMounted(() => {
  if (!gameStore.deck.length) {
    gameStore.fetchDeck()
    gameStore.fetchCards()
  }
})

function startBattle() {
  const myDeck = gameStore.deck.length >= 5 ? gameStore.deck
    : gameStore.cards.slice(0, 20)
  const oppDeck = generateOpponentDeck()
  engine.initBattle(myDeck, oppDeck)
  engine.phase = 'playing'
}

function generateOpponentDeck() {
  const avgLevel = 3
  return Array.from({ length: 20 }, (_, i) => ({
    id: `opp_${i}`,
    card_id: `opp_${i}`,
    name: `敌卡#${i + 1}`,
    level: Math.max(1, avgLevel + Math.floor(Math.random() * 3) - 1),
    atk: (Math.max(1, avgLevel + Math.floor(Math.random() * 3) - 1)) * 12,
    hp: (Math.max(1, avgLevel + Math.floor(Math.random() * 3) - 1)) * 8,
    category: 'infantry',
  }))
}

function selectAndPlay(card) {
  if (phase !== 'playing') return
  selectedCard.value = card
  // 自动选空车道
  const emptyLane = lanes.findIndex(l => l === null)
  if (emptyLane >= 0) {
    playToLane(card, emptyLane)
  }
}

function playToLane(card, laneIdx) {
  const result = engine.playCard(card.id || card.card_id, laneIdx)
  selectedCard.value = null
  selectedLane.value = -1
  if (result?.winner !== undefined) {
    // 对战结束
  }
}

function doSurrender() {
  const r = engine.surrenderBattle()
  // 提交投降结果
  const matchId = route.params.matchId || Date.now()
  gameStore.submitResult(matchId, 'opponent', 'B', true).catch(() => {})
}

function goResult() {
  const matchId = route.params.matchId || Date.now()
  gameStore.submitResult(matchId, winner === 'player' ? 'A' : 'B', 'A', winner !== 'player').catch(() => {})
  router.push(`/result/${matchId}`)
}
</script>

<template>
  <div class="flex flex-col w-full h-full">
    <header class="flex items-center justify-between px-6 py-3 border-b border-[#2d3a4a] bg-[#111827] shrink-0">
      <div class="flex items-center gap-4">
        <button @click="$router.push('/lobby')" class="btn btn-ghost text-sm">← 大厅</button>
        <h2 class="text-lg font-bold">段位排行榜</h2>
      </div>
      <div class="flex gap-2">
        <button v-for="a in alignments" :key="a.value"
          @click="filter = a.value"
          :class="['btn text-xs py-1 px-3', filter === a.value ? 'btn-primary' : 'btn-ghost']">
          {{ a.label }}
        </button>
      </div>
    </header>

    <main class="flex-1 overflow-auto p-4">
      <table class="w-full text-sm">
        <thead class="text-[#94a3b8] text-xs uppercase tracking-wider border-b border-[#2d3a4a]">
          <tr>
            <th class="text-left px-3 py-2 w-12">#</th>
            <th class="text-left px-3 py-2">玩家</th>
            <th class="text-left px-3 py-2">国家</th>
            <th class="text-left px-3 py-2">阵营</th>
            <th class="text-right px-3 py-2">段位</th>
            <th class="text-right px-3 py-2">分数</th>
            <th class="text-right px-3 py-2">胜</th>
            <th class="text-right px-3 py-2">负</th>
            <th class="text-right px-3 py-2">胜率</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(r, i) in rows" :key="i"
            :class="[ 'border-b border-[#1e293b] hover:bg-white/5 transition-colors',
              r.nickname === (user?.username || '') ? 'bg-blue-900/20' : '' ]">
            <td class="px-3 py-2">
              <span v-if="i < 3" class="text-lg">{{ ['🥇','🥈','🥉'][i] }}</span>
              <span v-else class="text-[#64748b]">{{ i + 1 }}</span>
            </td>
            <td class="px-3 py-2">
              <span :style="{ color: r.color_hex || '#e2e8f0' }" class="font-bold">{{ r.nickname }}</span>
            </td>
            <td class="px-3 py-2 text-[#94a3b8]">{{ r.country_name }}</td>
            <td class="px-3 py-2 text-xs">
              <span :class="[ 'px-2 py-0.5 rounded',
                r.alignment === 'covenant' ? 'bg-blue-900/30 text-blue-400' :
                r.alignment === 'alliance' ? 'bg-red-900/30 text-red-400' :
                'bg-zinc-800/30 text-zinc-400' ]">
                {{ r.alignment === 'covenant' ? '协约' : r.alignment === 'alliance' ? '同盟' : '中立' }}
              </span>
            </td>
            <td class="px-3 py-2 text-right text-[#22c55e]">{{ tierLabel(r.rank_tier) }}</td>
            <td class="px-3 py-2 text-right font-bold">{{ r.rank_score }}</td>
            <td class="px-3 py-2 text-right text-[#94a3b8]">{{ r.wins }}</td>
            <td class="px-3 py-2 text-right text-[#94a3b8]">{{ r.losses }}</td>
            <td class="px-3 py-2 text-right text-[#94a3b8]">{{ r.win_rate ? (r.win_rate * 100).toFixed(0) + '%' : '-' }}</td>
          </tr>
        </tbody>
      </table>

      <div v-if="rows.length === 0" class="text-[#475569] text-center py-20">
        暂无排行数据
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useGameStore } from '@/stores/game'
import { tierLabel } from '@/composables/format'

const router = useRouter()
const authStore = useAuthStore()
const gameStore = useGameStore()

const user = computed(() => authStore.user)
const filter = ref('')
const rows = ref([])

const alignments = [
  { value: '', label: '全部' },
  { value: 'covenant', label: '协约' },
  { value: 'alliance', label: '同盟' },
  { value: 'neutral', label: '中立' },
]

onMounted(async () => {
  await load()
})

async function load() {
  const data = await gameStore.fetchLeaderboard(filter.value, 50)
  rows.value = data || []
}
</script>

# module_05：前端架构与关键页面设计

> 本模块定义 TNO World War 多人卡牌对战游戏的前端工程规范、目录结构、状态管理、路由、关键组件、CSS 设计系统、动画方案及性能优化策略。
> **重要：实时通信统一使用原生 WebSocket API（wss://），不依赖 socket.io-client，以匹配 module_02 服务端原生 WebSocket 实现。**

---

## 1. 技术栈总览

| 层级 | 技术选型 | 版本要求 |
|------|---------|---------|
| 框架 | Vue 3 + TypeScript | ^3.4 + ^5.3 |
| 构建工具 | Vite | ^5.x |
| 状态管理 | Pinia | ^2.x |
| 路由 | vue-router | ^4.x |
| HTTP 客户端 | axios | ^1.x |
| UI 样式 | TailwindCSS + Headless UI | ^3.x + ^2.x |
| 动画 | GSAP | ^3.x |
| 图标 | lucide-vue-next | ^0.x |
| 实时通信 | 原生 WebSocket API | 内置 |
| 卡图格式 | WebP（lazy load） | — |

> **为何弃用 socket.io-client？** module_02 服务端采用原生 `asyncio.start_server`（WebSocket 握手基于 `websockets` 库），非 Socket.IO 协议。客户端强制使用原生 `WebSocket` 对象与 `ws://` / `wss://` 地址直连，保证协议对称。

---

## 2. 目录结构

```
src/
├── main.ts
├── App.vue
├── router/
│   └── index.ts
├── stores/
│   ├── auth.ts          # JWT + 用户信息
│   ├── player.ts        # 玩家状态（余额/段位/卡库/牌组）
│   ├── battle.ts        # 战斗状态（HP/车道/手牌/回合）
│   ├── pack.ts          # 卡包状态（已购/待开）
│   └── deck.ts          # 牌组编辑状态
├── api/
│   ├── client.ts        # Axios 实例 + 拦截器
│   ├── auth.ts          # 登录 / 刷新 Token
│   ├── player.ts        # 玩家数据 / 扣款
│   ├── battle.ts        # 匹配 / 战斗操作
│   ├── pack.ts          # 卡包列表 / 购买
│   └── deck.ts          # 牌组 CRUD
├── composables/
│   ├── useGameWs.ts     # WebSocket 封装（重连逻辑）
│   ├── useDragDrop.ts   # 拖拽（requestAnimationFrame）
│   ├── useVirtualScroll.ts
│   └── useGsapAnimations.ts
├── components/
│   ├── battle/
│   │   ├── BattleView.vue        # 战斗主视图
│   │   ├── HUD.vue               # 顶部 HUD（对手）
│   │   ├── MyHUD.vue             # 底部 HUD（自己）
│   │   ├── Lane.vue              # 单条车道
│   │   ├── CardSlot.vue          # 车道中的卡位
│   │   ├── HandCard.vue          # 手牌卡（可拖拽）
│   │   ├── TurnIndicator.vue     # 回合中央指示
│   │   ├── EndTurnButton.vue     # 结束回合按钮
│   │   └── BattleLog.vue         # 战斗日志（虚拟滚动）
│   ├── pack/
│   │   ├── PackList.vue          # 卡包商城
│   │   ├── PackCard.vue          # 单个卡包卡片
│   │   ├── CardPackOpening.vue   # 卡包开启动画
│   │   └── OpenedCard.vue        # 已开出的卡展示
│   ├── deck/
│   │   ├── DeckBuilder.vue       # 牌组编辑器
│   │   ├── LibraryPanel.vue     # 左侧卡库面板
│   │   ├── DeckPanel.vue         # 中间牌组面板
│   │   └── RecommendPanel.vue    # 右侧推荐面板
│   └── common/
│       ├── UnitCard.vue          # 通用卡组件（牌库/战场通用）
│       ├── RarityBadge.vue       # 稀有度标签
│       ├── CountryBadge.vue       # 国家徽章
│       ├── ResourceBar.vue       # 国力条
│       └── Modal.vue
├── assets/
│   ├── styles/
│   │   ├── main.css              # Tailwind 入口
│   │   └── variables.css         # TNO CSS 变量
│   └── images/
│       └── placeholders/          # M1 占位图
├── types/
│   ├── card.ts
│   ├── battle.ts
│   ├── player.ts
│   ├── pack.ts
│   └── api.ts
└── utils/
    ├── rarity.ts
    ├── country.ts
    └── format.ts
```

---

## 3. CSS 设计系统（TNO 冷战军政风格）

文件：`src/assets/styles/variables.css`

```css
/* ======================================================
   TNO 冷战军政风格设计系统 — CSS 变量
   冷灰深色主调 + 金色高亮 + 阵营色彩 + 稀有度梯度
   ====================================================== */

:root {
  /* ---- 背景色系 ---- */
  --bg-primary:   #121214;   /* 最深层背景（App 根/全屏底色） */
  --bg-panel:    #1f1f23;   /* 面板/卡片/对话框背景 */
  --bg-elevated: #2a2a30;   /* 浮起层（tooltips/下拉菜单） */
  --bg-hover:    #333340;   /* Hover 态 */

  /* ---- 边框 ---- */
  --border-subtle: #5c5c66;  /* 默认细分隔线 */
  --border-hot:    #d9a341;  /* 金色高亮（选中/聚焦/强调） */

  /* ---- 文字 ---- */
  --text-primary:   #e8e0c8;  /* 米白色主文字（深色背景上易读） */
  --text-secondary: #a8a094;  /* 次要说明文字 */
  --text-muted:    #6b6b6e;  /* 弱化/占位文字 */

  /* ---- 阵营色 ---- */
  --covenant:  #4d8cd9;   /* 协约国（Covenant）— 蓝 */
  --alliance:  #d94d4d;   /* 同盟国（Alliance）— 红 */
  --neutral:   #999988;   /* 中立国（Neutral）— 灰 */
  --player:    #d9a341;   /* 玩家高亮（复用 border-hot 金色） */

  /* ---- 状态色 ---- */
  --hp-red:        #c73838;  /* HP 红 */
  --economy-blue:  #4785d2;  /* 国力蓝 */
  --energy-yellow: #c9a227;  /* 能量/经济黄 */

  /* ---- 稀有度色（★数量对应） ---- */
  --rarity-1: #888888;   /* ★ 普通（无星级线） */
  --rarity-2: #b0b0b0;   /* ★★ 银灰 */
  --rarity-3: #6db47e;   /* ★★★ 绿 */
  --rarity-4: #4a90e2;   /* ★★★★ 蓝 */
  --rarity-5: #b366d9;   /* ★★★★★ 紫 */
  --rarity-6: #e89940;   /* ★★★★★★ 金 */

  /* ---- 科技等级色 ---- */
  --tech-tier-1: #888888;  /* T1 */
  --tech-tier-2: #6db47e;  /* T2 */
  --tech-tier-3: #4a90e2;  /* T3 */
  --tech-tier-4: #d94d4d;  /* T4 */

  /* ---- 阴影 ---- */
  --shadow-panel: 0 4px 24px rgba(0, 0, 0, 0.6);
  --shadow-card:  0 2px 12px rgba(0, 0, 0, 0.5);
  --glow-gold:    0 0 16px rgba(217, 163, 65, 0.6);

  /* ---- 圆角 ---- */
  --radius-sm: 4px;
  --radius-md: 8px;
  --radius-lg: 12px;

  /* ---- 过渡 ---- */
  --transition-fast:   150ms ease;
  --transition-normal: 250ms ease;
  --transition-slow:   400ms ease;
}
```

文件：`src/assets/styles/main.css`

```css
@import './variables.css';
@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  body {
    background-color: var(--bg-primary);
    color: var(--text-primary);
    font-family: 'Noto Sans SC', 'Inter', system-ui, sans-serif;
    /* 禁止选中拖拽时的文字 */
    user-select: none;
    -webkit-user-select: none;
  }

  /* 自定义滚动条 */
  ::-webkit-scrollbar { width: 6px; height: 6px; }
  ::-webkit-scrollbar-track { background: var(--bg-panel); }
  ::-webkit-scrollbar-thumb {
    background: var(--border-subtle);
    border-radius: 3px;
  }
  ::-webkit-scrollbar-thumb:hover { background: var(--border-hot); }

  /* 金色聚焦环 */
  :focus-visible {
    outline: 2px solid var(--border-hot);
    outline-offset: 2px;
  }
}

@layer components {
  /* 面板通用样式 */
  .tno-panel {
    background: var(--bg-panel);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-panel);
  }

  /* 金色高亮面板 */
  .tno-panel-hot {
    border-color: var(--border-hot);
    box-shadow: var(--shadow-panel), var(--glow-gold);
  }

  /* 稀有度文字颜色工具 */
  .rarity-1 { color: var(--rarity-1); }
  .rarity-2 { color: var(--rarity-2); }
  .rarity-3 { color: var(--rarity-3); }
  .rarity-4 { color: var(--rarity-4); }
  .rarity-5 { color: var(--rarity-5); }
  .rarity-6 { color: var(--rarity-6); }

  .rarity-border-1 { border-color: var(--rarity-1); }
  .rarity-border-2 { border-color: var(--rarity-2); }
  .rarity-border-3 { border-color: var(--rarity-3); }
  .rarity-border-4 { border-color: var(--rarity-4); }
  .rarity-border-5 { border-color: var(--rarity-5); }
  .rarity-border-6 { border-color: var(--rarity-6); }
}
```

---

## 4. Tailwind 配置

文件：`tailwind.config.ts`

```ts
import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{vue,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // 通过 var() 引用 CSS 变量
        bg: {
          primary:   'var(--bg-primary)',
          panel:     'var(--bg-panel)',
          elevated:  'var(--bg-elevated)',
          hover:     'var(--bg-hover)',
        },
        border: {
          subtle: 'var(--border-subtle)',
          hot:    'var(--border-hot)',
        },
        text: {
          primary:   'var(--text-primary)',
          secondary: 'var(--text-secondary)',
          muted:     'var(--text-muted)',
        },
        covenant:   'var(--covenant)',
        alliance:   'var(--alliance)',
        neutral:    'var(--neutral)',
        hp:         'var(--hp-red)',
        economy:    'var(--economy-blue)',
        energy:     'var(--energy-yellow)',
        rarity: {
          1: 'var(--rarity-1)',
          2: 'var(--rarity-2)',
          3: 'var(--rarity-3)',
          4: 'var(--rarity-4)',
          5: 'var(--rarity-5)',
          6: 'var(--rarity-6)',
        },
      },
      borderRadius: {
        sm: 'var(--radius-sm)',
        md: 'var(--radius-md)',
        lg: 'var(--radius-lg)',
      },
      boxShadow: {
        panel: 'var(--shadow-panel)',
        card:  'var(--shadow-card)',
        gold:  'var(--glow-gold)',
      },
    },
  },
  plugins: [],
} satisfies Config
```

---

## 5. 类型定义

文件：`src/types/card.ts`

```ts
export type Rarity   = 1 | 2 | 3 | 4 | 5 | 6
export type TechTier = 1 | 2 | 3 | 4
export type Faction  = 'covenant' | 'alliance' | 'neutral'

export interface UnitCard {
  card_id:     number
  country_id:  number
  name:        string
  rarity:      Rarity
  tech_tier:   TechTier
  faction:     Faction
  attack:      number
  hp:          number
  cost:        number          // 国力消耗
  description: string
  art_url:     string          // WebP 卡图 URL
  ability?:    string          // 特殊能力描述
  map_unit_id?: number         // 关联 map_units 表 id（编制卡）
}

export interface PlayerCard extends UnitCard {
  instance_id: number   // 玩家持有实例 ID（区分同名卡）
  count:       number   // 持有数量
}
```

文件：`src/types/battle.ts`

```ts
export type BattlePhase = 'idle' | 'mulligan' | 'play' | 'end'

export interface LaneState {
  lane_index:       number
  opponent_card:    import('./card').UnitCard | null
  player_card:      import('./card').UnitCard | null
  opponent_hp:      number
  player_hp:        number
  locked_this_turn: boolean
}

export interface BattleState {
  battle_id:       string
  phase:           BattlePhase
  turn:            number
  is_my_turn:      boolean
  turn_time_left:  number          // 秒
  player_hp:       number
  opponent_hp:    number
  player_hand:    import('./card').UnitCard[]
  opponent_hand:  number           // 面朝下数量
  lanes:           LaneState[]
  player_deck:     number           // 牌库剩余
  opponent_deck:   number
  battle_log:     BattleLogEntry[]
}

export interface BattleLogEntry {
  id:      number
  turn:    number
  message: string
  type:    'attack' | 'play' | 'system' | 'damage'
}
```

文件：`src/types/player.ts`

```ts
export interface PlayerInfo {
  user_id:        number
  nickname:       string
  country_id:     number
  faction:        import('./card').Faction
  balance:        number       // 黑元余额（单位：万，默认 /10000 显示）
  rank_score:     number       // 段位分
  rank_tier:      number       // 段位档次 1-5
  win_count:      number
  lose_count:     number
  streak_wins:    number
  daily_tasks:    DailyTask[]
}

export interface DailyTask {
  task_id:   number
  desc:      string
  progress:  number
  target:    number
  rewarded:  boolean
}
```

文件：`src/types/api.ts`

```ts
// 统一 API 响应包装
export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

// 分页
export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page:  number
  size:  number
}

// 错误码
export enum ApiCode {
  SUCCESS         = 0,
  UNAUTHORIZED    = 401,
  FORBIDDEN       = 403,
  NOT_FOUND       = 404,
  BALANCE_NOT_ENOUGH = 1001,
  SERVER_ERROR    = 500,
}
```

---

## 6. Axios 封装与 Token 刷新

文件：`src/api/client.ts`

```ts
import axios, { type AxiosInstance, type InternalAxiosRequestConfig } from 'axios'
import { useAuthStore } from '@/stores/auth'
import router from '@/router'
import { ApiCode } from '@/types/api'

const BASE_URL = import.meta.env.VITE_API_BASE_URL as string ?? 'https://api.tno-worldwar.example.com'

// ----------------- 基础实例 -----------------
const api: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 10_000,
  headers: { 'Content-Type': 'application/json' },
})

// ----------------- 请求拦截器 -----------------
api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const auth = useAuthStore()
    if (auth.access_token) {
      config.headers.set('Authorization', `Bearer ${auth.access_token}`)
    }
    return config
  },
  (error) => Promise.reject(error),
)

// ----------------- Token 刷新状态 -----------------
let isRefreshing = false
let refreshQueue: Array<(token: string) => void> = []

// ----------------- 响应拦截器 -----------------
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    const auth = useAuthStore()

    // 401 且未重试过 → 尝试刷新 Token
    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        // 队列等待
        return new Promise((resolve) => {
          refreshQueue.push((token: string) => {
            originalRequest.headers.set('Authorization', `Bearer ${token}`)
            resolve(api(originalRequest))
          })
        })
      }

      originalRequest._retry = true
      isRefreshing = true

      try {
        await auth.refreshAccessToken()
        refreshQueue.forEach((cb) => cb(auth.access_token!))
        refreshQueue = []
        originalRequest.headers.set('Authorization', `Bearer ${auth.access_token}`)
        return api(originalRequest)
      } catch {
        auth.logout()
        router.push('/login')
        return Promise.reject(error)
      } finally {
        isRefreshing = false
      }
    }

    // 全局错误提示
    const code = error.response?.data?.code ?? ApiCode.SERVER_ERROR
    if (code !== ApiCode.SUCCESS && code !== ApiCode.UNAUTHORIZED) {
      console.error(`[API Error] code=${code} message=${error.response?.data?.message}`)
    }

    return Promise.reject(error)
  },
)

export default api
```

---

## 7. Pinia Store 设计

### 7.1 auth.ts

文件：`src/stores/auth.ts`

```ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as authApi from '@/api/auth'
import type { ApiResponse } from '@/types/api'

export const useAuthStore = defineStore('auth', () => {
  // ---- State ----
  const access_token  = ref<string | null>(localStorage.getItem('access_token'))
  const refresh_token = ref<string | null>(localStorage.getItem('refresh_token'))
  const expires_at    = ref<number>(Number(localStorage.getItem('expires_at') ?? 0))
  const user_id       = ref<number | null>(null)

  // ---- Getters ----
  const isLoggedIn = computed(() => !!access_token.value)

  // ---- Actions ----
  async function login(platform_token: string): Promise<void> {
    const res = await authApi.loginByPlatform(platform_token)
    const d = (res as ApiResponse<{ access_token: string; refresh_token: string; expires_in: number; user_id: number }>).data
    _setTokens(d.access_token, d.refresh_token, d.expires_in, d.user_id)
  }

  async function refreshAccessToken(): Promise<void> {
    if (!refresh_token.value) throw new Error('No refresh token')
    const res = await authApi.refreshToken(refresh_token.value)
    const d = (res as ApiResponse<{ access_token: string; expires_in: number }>).data
    _setTokens(d.access_token, refresh_token.value!, d.expires_in, user_id.value!)
  }

  function logout(): void {
    access_token.value  = null
    refresh_token.value = null
    expires_at.value    = 0
    user_id.value       = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('expires_at')
  }

  function _setTokens(access: string, refresh: string, expiresIn: number, uid: number): void {
    access_token.value  = access
    refresh_token.value = refresh
    expires_at.value     = Date.now() + expiresIn * 1000
    user_id.value        = uid
    localStorage.setItem('access_token',  access)
    localStorage.setItem('refresh_token', refresh)
    localStorage.setItem('expires_at',    String(expires_at.value))
  }

  return { access_token, refresh_token, expires_at, user_id, isLoggedIn, login, refreshAccessToken, logout }
})
```

### 7.2 player.ts

文件：`src/stores/player.ts`

```ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as playerApi from '@/api/player'
import type { PlayerInfo, DailyTask } from '@/types/player'
import type { UnitCard, PlayerCard } from '@/types/card'

export const usePlayerStore = defineStore('player', () => {
  // ---- State ----
  const info        = ref<PlayerInfo | null>(null)
  const collection = ref<PlayerCard[]>([])   // 全部持有卡
  const isLoading  = ref(false)

  // ---- Getters ----
  const balance       = computed(() => info.value?.balance ?? 0)
  const rankScore     = computed(() => info.value?.rank_score ?? 0)
  const rankTier      = computed(() => info.value?.rank_tier ?? 1)
  const countryId     = computed(() => info.value?.country_id ?? 13)

  /** 按稀有度过滤 */
  const byRarity = computed(() => (rarity: number) =>
    collection.value.filter((c) => c.rarity === rarity))

  /** 按国家过滤 */
  const byCountry = computed(() => (cid: number) =>
    collection.value.filter((c) => c.country_id === cid))

  // ---- Actions ----
  async function fetchInfo(): Promise<void> {
    isLoading.value = true
    try {
      const res = await playerApi.getPlayerInfo()
      info.value = (res as any).data
    } finally {
      isLoading.value = false
    }
  }

  async function fetchCollection(): Promise<void> {
    const res = await playerApi.getCollection()
    collection.value = (res as any).data
  }

  /** 扣款后本地乐观更新 */
  function deductBalance(amount: number): void {
    if (info.value) info.value.balance -= amount
  }

  /** 获得新卡后添加到 collection */
  function addCards(cards: PlayerCard[]): void {
    cards.forEach((newCard) => {
      const existing = collection.value.find((c) => c.instance_id === newCard.instance_id)
      if (existing) {
        existing.count += newCard.count
      } else {
        collection.value.push(newCard)
      }
    })
  }

  return { info, collection, isLoading, balance, rankScore, rankTier, countryId, byRarity, byCountry, fetchInfo, fetchCollection, deductBalance, addCards }
})
```

### 7.3 battle.ts

文件：`src/stores/battle.ts`

```ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { useGameWs } from '@/composables/useGameWs'
import type { BattleState, BattlePhase, LaneState } from '@/types/battle'
import type { UnitCard } from '@/types/card'

export const useBattleStore = defineStore('battle', () => {
  // ---- State ----
  const state        = ref<BattleState | null>(null)
  const isInBattle   = ref(false)
  const isMatching   = ref(false)

  // ---- Getters ----
  const isMyTurn     = computed(() => state.value?.is_my_turn ?? false)
  const phase        = computed(() => state.value?.phase ?? 'idle')
  const turn         = computed(() => state.value?.turn ?? 0)
  const playerHp     = computed(() => state.value?.player_hp ?? 0)
  const opponentHp   = computed(() => state.value?.opponent_hp ?? 0)
  const myHand       = computed(() => state.value?.player_hand ?? [])
  const lanes        = computed(() => state.value?.lanes ?? [])
  const battleLog    = computed(() => state.value?.battle_log ?? [])

  // ---- WebSocket 引用 ----
  const { send, onMessage, connect, disconnect } = useGameWs()

  // ---- 消息处理 ----
  onMessage((msg: Record<string, unknown>) => {
    switch (msg.type) {
      case 'match_found':
        isMatching.value = false
        isInBattle.value  = true
        state.value      = msg.payload as BattleState
        break
      case 'battle_update':
        state.value = { ...(state.value ?? {}), ...(msg.payload as Partial<BattleState>) } as BattleState
        break
      case 'turn_start':
        if (state.value) state.value.is_my_turn = true
        break
      case 'turn_end':
        if (state.value) state.value.is_my_turn = false
        break
      case 'damage_dealt':
        _applyDamage(msg.payload as { target: 'player' | 'opponent'; hp: number })
        break
      case 'card_played':
        _applyCardPlayed(msg.payload as { lane_index: number; card: UnitCard })
        break
      case 'battle_end':
        _handleBattleEnd(msg.payload as { winner: 'player' | 'opponent'; rewards: Record<string, unknown> })
        break
    }
  })

  // ---- Actions ----
  async function findMatch(): Promise<void> {
    isMatching.value = true
    connect()
    send({ type: 'find_match', payload: {} })
  }

  function cancelMatch(): void {
    isMatching.value = false
    send({ type: 'cancel_match', payload: {} })
  }

  function playCard(card: UnitCard, targetLane: number): void {
    send({ type: 'play_card', payload: { card_id: card.card_id, lane_index: targetLane } })
  }

  function endTurn(): void {
    send({ type: 'end_turn', payload: {} })
  }

  function surrender(): void {
    send({ type: 'surrender', payload: {} })
  }

  function exitBattle(): void {
    state.value      = null
    isInBattle.value = false
    disconnect()
  }

  // ---- 内部 helpers ----
  function _applyDamage(payload: { target: 'player' | 'opponent'; hp: number }): void {
    if (!state.value) return
    if (payload.target === 'player')  state.value.player_hp   = payload.hp
    else                               state.value.opponent_hp = payload.hp
  }

  function _applyCardPlayed(payload: { lane_index: number; card: UnitCard }): void {
    if (!state.value) return
    const lane = state.value.lanes[payload.lane_index]
    if (lane) lane.player_card = payload.card
    // 从手牌移除
    state.value.player_hand = state.value.player_hand.filter(
      (c) => c.card_id !== payload.card.card_id,
    )
  }

  function _handleBattleEnd(payload: { winner: 'player' | 'opponent'; rewards: Record<string, unknown> }): void {
    // 触发奖励结算 UI，之后 exitBattle 由组件调用
    console.log('[Battle] End. Winner:', payload.winner, 'Rewards:', payload.rewards)
  }

  return {
    state, isInBattle, isMatching, isMyTurn, phase, turn,
    playerHp, opponentHp, myHand, lanes, battleLog,
    findMatch, cancelMatch, playCard, endTurn, surrender, exitBattle,
  }
})
```

### 7.4 pack.ts

文件：`src/stores/pack.ts`

```ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as packApi from '@/api/pack'
import { usePlayerStore } from './player'
import type { UnitCard } from '@/types/card'

export interface PackProduct {
  pack_id:       number
  name:          string
  country_id:    number          // 0 = 通用
  country_name:  string
  country_flag?: string
  tech_range:    [number, number] // [min_tier, max_tier]
  rarities:      number[]         // 包含的稀有度
  price:         number           // 黑元（万）
  guaranteed_rarity?: number      // 保底稀有度
}

export interface OpenedCard extends UnitCard {
  is_guaranteed: boolean
}

export const usePackStore = defineStore('pack', () => {
  // ---- State ----
  const products    = ref<PackProduct[]>([])
  const ownedPacks  = ref<{ pack_id: number; count: number }[]>([])  // 待开卡包
  const openingPack = ref<PackProduct | null>(null)
  const openedCards = ref<OpenedCard[]>([])

  // ---- Getters ----
  const myPacks   = computed(() => ownedPacks.value)
  const isOpening = computed(() => openingPack.value !== null)

  // ---- Actions ----
  async function fetchProducts(): Promise<void> {
    const res = await packApi.getPackList()
    products.value = (res as any).data
  }

  async function buyPack(packId: number): Promise<void> {
    const playerStore = usePlayerStore()
    const product    = products.value.find((p) => p.pack_id === packId)
    if (!product) throw new Error('Pack not found')

    // 乐观扣款
    playerStore.deductBalance(product.price)

    try {
      const res = await packApi.purchasePack(packId)
      const d = (res as any).data
      // 增加待开卡包数量
      const existing = ownedPacks.value.find((p) => p.pack_id === packId)
      if (existing) existing.count += 1
      else ownedPacks.value.push({ pack_id: packId, count: 1 })
    } catch {
      // 扣款回滚
      playerStore.info!.balance += product.price
      throw
    }
  }

  async function openPack(packId: number): Promise<void> {
    const res = await packApi.openPack(packId)
    const d   = (res as any).data
    openingPack.value = products.value.find((p) => p.pack_id === packId) ?? null
    openedCards.value = d.cards as OpenedCard[]

    // 减少待开数量
    const entry = ownedPacks.value.find((p) => p.pack_id === packId)
    if (entry) {
      entry.count -= 1
      if (entry.count <= 0) ownedPacks.value = ownedPacks.value.filter((p) => p.pack_id !== packId)
    }
  }

  function confirmOpened(): void {
    const playerStore = usePlayerStore()
    playerStore.addCards(
      openedCards.value.map((c) => ({
        ...c,
        instance_id: 0, // 后端返回 instance_id
        count: 1,
      } as any)),
    )
    openingPack.value = null
    openedCards.value = []
  }

  return { products, ownedPacks, openingPack, openedCards, myPacks, isOpening, fetchProducts, buyPack, openPack, confirmOpened }
})
```

### 7.5 deck.ts

文件：`src/stores/deck.ts`

```ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as deckApi from '@/api/deck'
import type { PlayerCard } from '@/types/card'

export interface DeckCard {
  instance_id: number
  card:        PlayerCard
}

export interface DeckConfig {
  deck_id:      number
  name:         string
  cards:        DeckCard[]         // 20 张
  lineup_cards: DeckCard[]        // 3 张编制卡
}

export const useDeckStore = defineStore('deck', () => {
  // ---- State ----
  const allDecks     = ref<DeckConfig[]>([])
  const currentDeck  = ref<DeckConfig | null>(null)
  const isDirty      = ref(false)          // 是否有未保存修改

  // ---- 筛选状态 ----
  const filterCountry   = ref<number | null>(null)
  const filterTechTier   = ref<number | null>(null)
  const filterRarity     = ref<number | null>(null)
  const filterKeyword    = ref('')

  // ---- Getters ----
  const deckCardCount  = computed(() => currentDeck.value?.cards.length ?? 0)
  const lineupCardCount = computed(() => currentDeck.value?.lineup_cards.length ?? 0)

  const totalAttack = computed(() => {
    if (!currentDeck.value) return 0
    return currentDeck.value.cards.reduce((sum, dc) => sum + dc.card.attack, 0)
  })
  const totalHp = computed(() => {
    if (!currentDeck.value) return 0
    return currentDeck.value.cards.reduce((sum, dc) => sum + dc.card.hp, 0)
  })
  const avgCost = computed(() => {
    const cards = currentDeck.value?.cards ?? []
    if (!cards.length) return 0
    return cards.reduce((s, dc) => s + dc.card.cost, 0) / cards.length
  })

  // ---- Actions ----
  async function fetchDecks(): Promise<void> {
    const res = await deckApi.getDecks()
    allDecks.value = (res as any).data
    if (allDecks.value.length && !currentDeck.value) {
      currentDeck.value = allDecks.value[0]
    }
  }

  function selectDeck(deckId: number): void {
    currentDeck.value = allDecks.value.find((d) => d.deck_id === deckId) ?? null
    isDirty.value    = false
  }

  function addCardToDeck(card: PlayerCard): boolean {
    if (!currentDeck.value) return false
    if (deckCardCount.value >= 20) return false
    currentDeck.value.cards.push({ instance_id: card.instance_id, card })
    isDirty.value = true
    return true
  }

  function removeCardFromDeck(instanceId: number): void {
    if (!currentDeck.value) return
    currentDeck.value.cards = currentDeck.value.cards.filter((dc) => dc.instance_id !== instanceId)
    isDirty.value = true
  }

  function addLineupCard(card: PlayerCard): boolean {
    if (!currentDeck.value) return false
    if (lineupCardCount.value >= 3) return false
    currentDeck.value.lineup_cards.push({ instance_id: card.instance_id, card })
    isDirty.value = true
    return true
  }

  async function saveDeck(): Promise<void> {
    if (!currentDeck.value) return
    await deckApi.saveDeck({
      deck_id:       currentDeck.value.deck_id,
      cards:         currentDeck.value.cards,
      lineup_cards:  currentDeck.value.lineup_cards,
    })
    isDirty.value = false
  }

  return {
    allDecks, currentDeck, isDirty, deckCardCount, lineupCardCount,
    totalAttack, totalHp, avgCost,
    filterCountry, filterTechTier, filterRarity, filterKeyword,
    fetchDecks, selectDeck, addCardToDeck, removeCardFromDeck,
    addLineupCard, saveDeck,
  }
})
```

---

## 8. WebSocket 客户端封装

文件：`src/composables/useGameWs.ts`

```typescript
import { ref, onUnmounted } from 'vue'

type MessageHandler = (msg: Record<string, unknown>) => void

interface UseGameWsReturn {
  connect:    () => void
  disconnect: () => void
  send:       (msg: Record<string, unknown>) => void
  onMessage:  (handler: MessageHandler) => void
  isConnected: () => boolean
}

export function useGameWs(url?: string): UseGameWsReturn {
  const WS_URL = url ?? (import.meta.env.VITE_WS_URL as string ?? 'wss://api.tno-worldwar.example.com/game')

  let socket: WebSocket | null = null
  const handlers: MessageHandler[] = []
  const connected = ref(false)

  // 重连状态
  let retryCount    = 0
  let retryTimer: ReturnType<typeof setTimeout> | null = null
  const MAX_RETRIES = 3
  const RETRY_INTERVAL_MS = 5000

  function connect(): void {
    if (socket && socket.readyState === WebSocket.OPEN) return

    socket = new WebSocket(WS_URL)

    socket.onopen = () => {
      connected.value = true
      retryCount     = 0
      console.log('[WS] Connected:', WS_URL)
    }

    socket.onmessage = (event: MessageEvent) => {
      try {
        const msg = JSON.parse(event.data as string) as Record<string, unknown>
        handlers.forEach((h) => h(msg))
      } catch (e) {
        console.error('[WS] Parse error:', e)
      }
    }

    socket.onerror = (err) => {
      console.error('[WS] Error:', err)
    }

    socket.onclose = () => {
      connected.value = false
      socket = null
      // 自动重连逻辑
      if (retryCount < MAX_RETRIES) {
        retryCount++
        console.warn(`[WS] Disconnected. Retry ${retryCount}/${MAX_RETRIES} in ${RETRY_INTERVAL_MS}ms`)
        retryTimer = setTimeout(connect, RETRY_INTERVAL_MS)
      } else {
        console.error('[WS] Max retries reached. Giving up.')
        retryCount = 0
      }
    }
  }

  function disconnect(): void {
    if (retryTimer) {
      clearTimeout(retryTimer)
      retryTimer = null
    }
    retryCount = 0
    if (socket) {
      socket.close()
      socket = null
    }
    connected.value = false
  }

  function send(msg: Record<string, unknown>): void {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify(msg))
    } else {
      console.warn('[WS] Cannot send — not connected:', msg)
    }
  }

  function onMessage(handler: MessageHandler): void {
    handlers.push(handler)
  }

  function isConnected(): boolean {
    return connected.value
  }

  // 组件销毁时自动断开
  onUnmounted(disconnect)

  return { connect, disconnect, send, onMessage, isConnected }
}
```

---

## 9. 路由配置

文件：`src/router/index.ts`

```ts
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { requiresAuth: false },
    },
    {
      path: '/',
      component: () => import('@/views/MainLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        { path: '',          redirect: '/battle' },
        { path: 'battle',   name: 'battle',   component: () => import('@/components/battle/BattleView.vue') },
        { path: 'packs',    name: 'packs',    component: () => import('@/components/pack/PackList.vue') },
        { path: 'deck',     name: 'deck',     component: () => import('@/components/deck/DeckBuilder.vue') },
        { path: 'collection', name: 'collection', component: () => import('@/views/CollectionView.vue') },
        { path: 'profile',  name: 'profile', component: () => import('@/views/ProfileView.vue') },
      ],
    },
    // 匹配等待页
    {
      path: '/matching',
      name: 'matching',
      component: () => import('@/views/MatchingView.vue'),
      meta: { requiresAuth: true },
    },
    // 404
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

// 全局导航守卫
router.beforeEach((to, _from, next) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.isLoggedIn) {
    next({ name: 'login', query: { redirect: to.fullPath } })
  } else {
    next()
  }
})

export default router
```

---

## 10. 关键组件设计

### 10.1 BattleView.vue — 战斗主界面（1920×1080 基准）

文件：`src/components/battle/BattleView.vue`

```vue
<template>
  <div class="relative w-full h-screen overflow-hidden select-none" style="background:var(--bg-primary)">
    <!-- 背景纹理 -->
    <div class="absolute inset-0 opacity-5 pointer-events-none"
         style="background-image:repeating-linear-gradient(0deg,transparent,transparent 40px,var(--border-subtle) 40px,var(--border-subtle) 41px)" />

    <!-- ====== 对手 HUD (y: 0-180) ====== -->
    <HUD
      :player="opponentInfo"
      :hp="battleStore.opponentHp"
      :max-hp="INITIAL_HP"
      :deck-count="battleStore.state?.opponent_deck ?? 0"
      position="top"
      class="absolute left-0 right-0 top-0"
      style="height:180px"
    />

    <!-- ====== 对手手牌区 (y: 180-300) ====== -->
    <div
      class="absolute left-1/2 -translate-x-1/2 flex gap-3 items-center justify-center"
      style="top:180px;height:120px"
    >
      <div
        v-for="i in battleStore.state?.opponent_hand ?? 0"
        :key="i"
        class="w-20 h-28 rounded-lg border"
        style="background:var(--bg-panel);border-color:var(--border-subtle)"
      />
    </div>

    <!-- ====== 对手战场 (y: 300-540) ====== -->
    <div
      class="absolute left-0 right-0 flex flex-col gap-1 px-4"
      style="top:300px;height:240px"
    >
      <Lane
        v-for="(lane, idx) in opponentLanes"
        :key="`opp-${idx}`"
        :lane="lane"
        :is-opponent="true"
        style="height:48px"
      />
    </div>

    <!-- ====== 中央回合指示器 (y: 540-600) ====== -->
    <TurnIndicator
      :turn="battleStore.turn"
      :is-my-turn="battleStore.isMyTurn"
      class="absolute left-1/2 -translate-x-1/2"
      style="top:540px;height:60px"
    />

    <!-- ====== 我方战场 (y: 600-840) ====== -->
    <div
      class="absolute left-0 right-0 flex flex-col gap-1 px-4"
      style="top:600px;height:240px"
    >
      <Lane
        v-for="(lane, idx) in playerLanes"
        :key="`me-${idx}`"
        :lane="lane"
        :is-opponent="false"
        :draggable="battleStore.isMyTurn"
        :available="battleStore.isMyTurn"
        style="height:48px"
        @card-dropped="(card) => battleStore.playCard(card, idx)"
      />
    </div>

    <!-- ====== 我方手牌区 (y: 840-960) ====== -->
    <div
      class="absolute left-0 right-0 flex gap-2 items-end justify-center px-4"
      style="top:840px;height:120px"
    >
      <HandCard
        v-for="card in battleStore.myHand"
        :key="card.card_id"
        :card="card"
        :disabled="!battleStore.isMyTurn"
        draggable
        class="cursor-grab active:cursor-grabbing hover:-translate-y-3 transition-transform"
        style="width:90px;height:110px"
        @dragstart="onDragStart(card)"
        @dragend="onDragEnd"
      />
    </div>

    <!-- ====== 我方 HUD (y: 960-1080) ====== -->
    <MyHUD
      :player="myInfo"
      :hp="battleStore.playerHp"
      :max-hp="INITIAL_HP"
      :deck-count="battleStore.state?.player_deck ?? 0"
      :turn-time-left="battleStore.state?.turn_time_left ?? 0"
      class="absolute left-0 right-0 bottom-0"
      style="height:120px"
    >
      <button
        class="px-8 py-3 rounded-lg font-bold text-lg transition-all"
        :disabled="!battleStore.isMyTurn"
        :class="battleStore.isMyTurn
          ? 'bg-yellow-600 hover:bg-yellow-500 text-white shadow-gold cursor-pointer'
          : 'bg-gray-700 text-gray-500 cursor-not-allowed'"
        @click="battleStore.endTurn()"
      >
        结束回合
      </button>
    </MyHUD>

    <!-- ====== 战斗日志 ====== -->
    <BattleLog
      :entries="battleStore.battleLog"
      class="absolute right-2 top-1/2 -translate-y-1/2 w-64"
      style="max-height:400px"
    />

    <!-- ====== 拖拽预览 ====== -->
    <div
      v-if="draggingCard"
      class="fixed pointer-events-none z-50 opacity-80"
      :style="{ left: `${dragPos.x}px`, top: `${dragPos.y}px` }"
    >
      <HandCard :card="draggingCard" style="width:90px;height:110px" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { useBattleStore } from '@/stores/battle'
import HUD          from './HUD.vue'
import MyHUD        from './MyHUD.vue'
import Lane         from './Lane.vue'
import HandCard     from './HandCard.vue'
import TurnIndicator from './TurnIndicator.vue'
import BattleLog    from './BattleLog.vue'
import type { UnitCard } from '@/types/card'

const INITIAL_HP = 30

const battleStore = useBattleStore()

const myInfo = computed(() => ({
  nickname: '我方玩家',
  country_id: 13,
  faction: 'covenant' as const,
}))

const opponentInfo = computed(() => ({
  nickname: '对手',
  country_id: 14,
  faction: 'covenant' as const,
}))

// 分离车道：前5条对手，后5条自己
const allLanes = computed(() => battleStore.lanes)
const opponentLanes = computed(() => allLanes.value.slice(0, 5))
const playerLanes   = computed(() => allLanes.value.slice(5, 10))

// 拖拽状态
const draggingCard = ref<UnitCard | null>(null)
const dragPos       = ref({ x: 0, y: 0 })

function onDragStart(card: UnitCard): void {
  draggingCard.value = card
}

function onDragEnd(): void {
  draggingCard.value = null
}

onMounted(() => {
  document.addEventListener('dragover', (e: DragEvent) => {
    if (draggingCard.value) {
      dragPos.value = { x: e.clientX - 45, y: e.clientY - 55 }
    }
  })
})
</script>
```

### 10.2 Lane.vue — 单条车道

文件：`src/components/battle/Lane.vue`

```vue
<template>
  <div
    class="relative flex items-center gap-1 px-2 rounded-md border transition-colors"
    :class="[
      available ? 'border-dashed border-yellow-700/50 hover:border-yellow-600' : 'border-transparent',
      isOpponent ? 'flex-row-reverse' : 'flex-row',
    ]"
    :style="{ background: available ? 'rgba(217,163,65,0.05)' : 'transparent' }"
    @dragover.prevent
    @drop="onDrop"
  >
    <!-- 左侧：对手/我方卡位 -->
    <CardSlot
      v-if="isOpponent"
      :card="lane.opponent_card"
      :hp="lane.opponent_hp"
      :is-opponent="true"
    />
    <CardSlot
      v-else
      :card="lane.player_card"
      :hp="lane.player_hp"
      :is-opponent="false"
      :locked="lane.locked_this_turn"
    />

    <!-- 车道编号 -->
    <div
      class="absolute left-1/2 -translate-x-1/2 text-xs font-mono opacity-30"
      :style="{ color: 'var(--text-muted)' }"
    >
      {{ lane.lane_index + 1 }}
    </div>

    <!-- 右侧：我方/对手卡位（镜像） -->
    <CardSlot
      v-if="isOpponent"
      :card="lane.player_card"
      :hp="lane.player_hp"
      :is-opponent="false"
    />
    <CardSlot
      v-else
      :card="lane.opponent_card"
      :hp="lane.opponent_hp"
      :is-opponent="true"
    />
  </div>
</template>

<script setup lang="ts">
import type { LaneState } from '@/types/battle'
import type { UnitCard } from '@/types/card'
import CardSlot from './CardSlot.vue'

interface Props {
  lane:       LaneState
  isOpponent: boolean
  available?: boolean
  draggable?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  available: false,
  draggable: false,
})

const emit = defineEmits<{
  'card-dropped': [card: UnitCard]
}>()

function onDrop(e: DragEvent): void {
  e.preventDefault()
  const cardJson = e.dataTransfer?.getData('application/json')
  if (!cardJson) return
  try {
    const card: UnitCard = JSON.parse(cardJson)
    emit('card-dropped', card)
  } catch {}
}
</script>
```

### 10.3 HandCard.vue — 可拖拽手牌

文件：`src/components/battle/HandCard.vue`

```vue
<template>
  <div
    class="relative rounded-lg border overflow-hidden flex flex-col"
    :class="[disabled ? 'opacity-60' : 'hover:shadow-gold hover:border-yellow-500']"
    :style="{
      borderColor: `var(--rarity-${card.rarity})`,
      background: 'var(--bg-panel)',
    }"
    draggable="true"
  >
    <!-- 卡图 -->
    <div class="flex-1 bg-gray-800 overflow-hidden">
      <img
        v-if="card.art_url"
        :src="card.art_url"
        :alt="card.name"
        class="w-full h-full object-cover"
        loading="lazy"
      />
      <div v-else class="w-full h-full flex items-center justify-center text-xs" style="color:var(--text-muted)">
        {{ card.name }}
      </div>
    </div>

    <!-- 底部属性条 -->
    <div class="flex items-center justify-between px-1 py-0.5 text-xs font-bold">
      <!-- 攻击 -->
      <div class="flex items-center gap-0.5">
        <span class="text-red-400">⚔</span>
        <span style="color:var(--hp-red)">{{ card.attack }}</span>
      </div>
      <!-- 费用 -->
      <div
        class="w-5 h-5 rounded-full flex items-center justify-center text-xs font-bold"
        style="background:var(--economy-blue);color:white"
      >
        {{ card.cost }}
      </div>
      <!-- HP -->
      <div class="flex items-center gap-0.5">
        <span class="text-red-400">❤</span>
        <span style="color:var(--hp-red)">{{ card.hp }}</span>
      </div>
    </div>

    <!-- 稀有度光晕（高稀有度额外边框发光） -->
    <div
      v-if="card.rarity >= 5"
      class="absolute inset-0 rounded-lg pointer-events-none"
      :style="{ boxShadow: `inset 0 0 12px var(--rarity-${card.rarity})` }"
    />
  </div>
</template>

<script setup lang="ts">
import type { UnitCard } from '@/types/card'

interface Props {
  card:     UnitCard
  disabled?: boolean
}

withDefaults(defineProps<Props>(), { disabled: false })
</script>
```

### 10.4 HUD.vue / MyHUD.vue — 玩家状态栏

文件：`src/components/battle/HUD.vue`

```vue
<template>
  <div
    class="flex items-center gap-4 px-6 py-3 tno-panel"
    :class="position === 'top' ? 'flex-row-reverse' : 'flex-row'"
  >
    <!-- 国家徽章 -->
    <CountryBadge :country-id="player.country_id" size="lg" />

    <!-- 名称 -->
    <div class="flex flex-col">
      <span class="font-bold text-base" style="color:var(--text-primary)">{{ player.nickname }}</span>
      <span class="text-xs" :style="{ color: `var(--${player.faction})` }">
        {{ factionName }}
      </span>
    </div>

    <!-- HP 条 -->
    <div class="flex flex-col flex-1 gap-1">
      <div class="flex justify-between text-xs">
        <span style="color:var(--hp-red)">❤ HP</span>
        <span class="font-mono" :style="{ color: 'var(--text-secondary)' }">{{ hp }} / {{ maxHp }}</span>
      </div>
      <div class="h-3 rounded-full overflow-hidden" style="background:var(--bg-primary)">
        <div
          class="h-full rounded-full transition-all duration-500"
          :style="{
            width: `${(hp / maxHp) * 100}%`,
            background: hpPercent > 50 ? 'var(--hp-red)' : '#ff4444',
          }"
        />
      </div>
    </div>

    <!-- 牌库数 -->
    <div class="flex flex-col items-center">
      <div
        class="w-10 h-14 rounded border flex items-center justify-center font-mono text-sm font-bold"
        style="background:var(--bg-primary);border-color:var(--border-subtle);color:var(--text-secondary)"
      >
        {{ deckCount }}
      </div>
      <span class="text-xs mt-0.5" style="color:var(--text-muted)">牌库</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import CountryBadge from '@/components/common/CountryBadge.vue'
import type { Faction } from '@/types/card'

interface PlayerMini {
  nickname:   string
  country_id: number
  faction:    Faction
}

interface Props {
  player:    PlayerMini
  hp:        number
  maxHp:     number
  deckCount: number
  position:  'top' | 'bottom'
}

const props = defineProps<Props>()

const hpPercent = computed(() => (props.hp / props.maxHp) * 100)

const factionName = computed(() => ({
  covenant: '协约国', alliance: '同盟国', neutral: '中立国',
}[props.player.faction]))
</script>
```

文件：`src/components/battle/MyHUD.vue`（继承 HUD，增加回合计时和结束按钮插槽）

```vue
<template>
  <div class="flex items-center gap-4 px-6 py-3 tno-panel">
    <!-- 余额 -->
    <div class="flex flex-col items-center">
      <span class="text-xs" style="color:var(--text-muted)">黑元</span>
      <span class="font-mono font-bold text-sm" style="color:var(--energy-yellow)">
        {{ formatBalance(playerStore.balance) }}
      </span>
    </div>

    <!-- 国力条 -->
    <ResourceBar :current="energy" :max="maxEnergy" class="flex-1" />

    <!-- 倒计时 -->
    <div class="flex flex-col items-center">
      <span class="text-xs" style="color:var(--text-muted)">回合</span>
      <span
        class="font-mono text-2xl font-bold"
        :style="{ color: timeLeft <= 5 ? 'var(--hp-red)' : 'var(--border-hot)' }"
      >
        {{ turnTimeLeft }}
      </span>
    </div>

    <!-- 结束回合按钮（插槽） -->
    <slot />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { usePlayerStore } from '@/stores/player'
import ResourceBar from '@/components/common/ResourceBar.vue'

interface Props {
  hp:           number
  maxHp:        number
  deckCount:   number
  turnTimeLeft: number
}

const props = defineProps<Props>()
const playerStore = usePlayerStore()

const energy    = computed(() => Math.min(props.turnTimeLeft * 2, 10))  // 简化：回合剩余越多国力越多
const maxEnergy = 10

function formatBalance(balance: number): string {
  if (balance >= 10_000) return `${(balance / 10_000).toFixed(1)}亿`
  if (balance >= 100)   return `${(balance / 100).toFixed(0)}万`
  return `${balance}`
}
</script>
```

### 10.5 PackList.vue — 卡包商城

文件：`src/components/pack/PackList.vue`

```vue
<template>
  <div class="min-h-screen" style="background:var(--bg-primary)">
    <!-- 顶部：余额 + 警告条 -->
    <div class="sticky top-0 z-10 tno-panel border-b px-6 py-4 flex items-center gap-4">
      <div class="flex flex-col">
        <span class="text-xs" style="color:var(--text-muted)">我的黑元余额</span>
        <span class="font-mono font-bold text-xl" style="color:var(--energy-yellow)">
          {{ formatBalance(playerStore.balance) }}
        </span>
      </div>
      <!-- 500亿警告条 -->
      <div
        v-if="playerStore.balance >= 500_00_00_000"
        class="flex-1 h-2 rounded-full overflow-hidden"
        style="background:var(--bg-primary)"
      >
        <div
          class="h-full rounded-full"
          style="background:var(--hp-red);width:100%"
        />
      </div>
      <span v-if="playerStore.balance >= 500_00_00_000" class="text-xs font-bold" style="color:var(--hp-red)">
        ⚠ 已达上限 500亿
      </span>
    </div>

    <!-- Tab 切换：本国 / 盟国 -->
    <div class="flex gap-2 px-6 py-4">
      <button
        v-for="tab in tabs" :key="tab.key"
        class="px-4 py-2 rounded-lg text-sm font-bold transition-all"
        :class="activeTab === tab.key
          ? 'tno-panel-hot text-white'
          : 'tno-panel text-gray-400 hover:text-white'"
        @click="activeTab = tab.key"
      >
        {{ tab.label }}
      </button>
    </div>

    <!-- 卡包网格 -->
    <div class="px-6 pb-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
      <PackCard
        v-for="pack in filteredPacks"
        :key="pack.pack_id"
        :pack="pack"
        :owned-count="getOwnedCount(pack.pack_id)"
        :can-afford="playerStore.balance >= pack.price"
        @buy="handleBuy"
        @open="handleOpen"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { usePackStore, type PackProduct } from '@/stores/pack'
import { usePlayerStore } from '@/stores/player'
import PackCard from './PackCard.vue'

const packStore   = usePackStore()
const playerStore = usePlayerStore()
const activeTab   = ref<'home' | 'ally'>('home')

const tabs = [
  { key: 'home', label: '本国卡包' },
  { key: 'ally', label: '盟国卡包' },
]

const filteredPacks = computed(() =>
  packStore.products.filter((p) =>
    activeTab.value === 'home'
      ? p.country_id === playerStore.countryId
      : p.country_id !== playerStore.countryId,
  ),
)

function getOwnedCount(packId: number): number {
  return packStore.ownedPacks.find((p) => p.pack_id === packId)?.count ?? 0
}

async function handleBuy(pack: PackProduct): Promise<void> {
  await packStore.buyPack(pack.pack_id)
}

async function handleOpen(packId: number): Promise<void> {
  await packStore.openPack(packId)
  // 跳转到开包动画页
  // router.push(`/pack-open/${packId}`)
}

function formatBalance(n: number): string {
  if (n >= 10_000) return `${(n / 10_000).toFixed(1)}亿`
  if (n >= 100)    return `${(n / 100).toFixed(0)}万`
  return `${n}`
}

onMounted(async () => {
  await Promise.all([packStore.fetchProducts(), playerStore.fetchInfo()])
})
</script>
```

### 10.6 CardPackOpening.vue — 卡包开启 GSAP 动画

文件：`src/components/pack/CardPackOpening.vue`

```vue
<template>
  <div
    class="fixed inset-0 flex items-center justify-center z-50"
    style="background:rgba(0,0,0,0.92)"
  >
    <!-- 卡包封面（动画对象） -->
    <div ref="packRef" class="relative w-48 h-64 rounded-xl overflow-hidden cursor-pointer"
         @click="startOpening">
      <img
        :src="`/packs/${pack?.pack_id ?? 0}.webp`"
        alt="卡包"
        class="w-full h-full object-cover"
      />
      <div class="absolute inset-0 flex items-center justify-center">
        <span class="font-bold text-white text-xl drop-shadow-lg">{{ pack?.name }}</span>
      </div>
    </div>

    <!-- 5张已开卡（弹出后放置于此） -->
    <div class="absolute inset-0 pointer-events-none">
      <div
        v-for="(card, i) in packStore.openedCards"
        :key="card.card_id"
        :ref="(el) => { if (el) cardRefs[i] = el as HTMLElement }"
        class="absolute left-1/2 top-1/2"
        :class="card.is_guaranteed ? 'card-guaranteed' : ''"
        :style="{
          '--i': i,
          transform: 'translate(-50%,-50%) scale(0)',
        }"
      >
        <UnitCard :card="card" style="width:120px;height:160px" />
        <!-- 保底金色光晕 -->
        <div
          v-if="card.is_guaranteed"
          class="absolute inset-0 rounded-lg animate-pulse"
          style="box-shadow:0 0 30px var(--rarity-6)"
        />
      </div>
    </div>

    <!-- 确认按钮 -->
    <button
      v-if="showConfirm"
      class="absolute bottom-20 px-8 py-3 rounded-lg font-bold text-white transition-all pointer-events-auto"
      style="background:var(--border-hot)"
      @click="confirm"
    >
      确认收入卡库
    </button>

    <!-- 提示 -->
    <p class="absolute bottom-8 text-sm" style="color:var(--text-muted)">
      点击卡包开始开启
    </p>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted } from 'vue'
import gsap from 'gsap'
import { usePackStore } from '@/stores/pack'
import UnitCard from '@/components/common/UnitCard.vue'

const packStore = usePackStore()
const pack      = computed(() => packStore.openingPack)

const packRef    = ref<HTMLElement | null>(null)
const cardRefs   = (ref<HTMLElement | null>([]) as any)
const showConfirm = ref(false)

async function startOpening(): Promise<void> {
  if (!packRef.value) return

  // 1. 卡包翻转 360°
  await gsap.to(packRef.value, {
    rotateY: 360,
    duration: 0.6,
    ease: 'power2.inOut',
  })

  // 2. 缩小消失
  await gsap.to(packRef.value, {
    scale: 0,
    opacity: 0,
    duration: 0.4,
  })

  // 等待开包 API 返回（packStore.openedCards 有值）
  await waitForCards()

  // 3. 5张卡从中心弹出散开
  const tl = gsap.timeline()
  cardRefs.value.forEach((el: HTMLElement, i: number) => {
    const angle = ((i / cardRefs.value.length) * 360 - 90) * (Math.PI / 180)
    const dist  = 280
    const x = Math.cos(angle) * dist
    const y = Math.sin(angle) * dist

    tl.to(el, {
      x,
      y,
      scale: 1,
      duration: 0.5,
      ease: 'back.out(1.7)',
    }, i * 0.08)
  })

  // 4. 依次翻转卡面
  await tl.then()
  cardRefs.value.forEach((el: HTMLElement, i: number) => {
    const isGuaranteed = packStore.openedCards[i]?.is_guaranteed
    gsap.to(el, {
      rotateY: 720,
      duration: 0.6,
      delay: i * 0.15,
      ease: 'power2.inOut',
    })
  })

  // 5. 保底卡金色光晕特效（额外延迟）
  const guaranteedCard = cardRefs.value.find((el: HTMLElement, i: number) =>
    packStore.openedCards[i]?.is_guaranteed,
  )
  if (guaranteedCard) {
    gsap.to(guaranteedCard, {
      boxShadow: '0 0 40px var(--rarity-6)',
      repeat: 3,
      yoyo: true,
      duration: 0.4,
      delay: cardRefs.value.length * 0.15 + 0.3,
    })
  }

  // 6. 显示确认按钮
  setTimeout(() => { showConfirm.value = true }, 1500)
}

function confirm(): void {
  packStore.confirmOpened()
}

function waitForCards(): Promise<void> {
  return new Promise((resolve) => {
    const check = () => {
      if (packStore.openedCards.length > 0) resolve()
      else setTimeout(check, 50)
    }
    check()
  })
}

import { computed } from 'vue'
</script>

<style scoped>
.card-guaranteed {
  filter: drop-shadow(0 0 16px var(--rarity-6));
}
</style>
```

### 10.7 DeckBuilder.vue — 牌组编辑器

文件：`src/components/deck/DeckBuilder.vue`

```vue
<template>
  <div class="min-h-screen flex" style="background:var(--bg-primary)">
    <!-- ====== 左侧：卡库面板 ====== -->
    <LibraryPanel
      class="w-80 flex-shrink-0 border-r overflow-y-auto"
      style="height:100vh;border-color:var(--border-subtle)"
      @card-click="deckStore.addCardToDeck"
    />

    <!-- ====== 中间：当前牌组 ====== -->
    <div class="flex-1 flex flex-col px-4 py-4 gap-4 overflow-hidden">
      <!-- 牌组选择 -->
      <div class="flex items-center gap-3">
        <select
          v-model="selectedDeckId"
          class="px-3 py-2 rounded-md tno-panel text-sm"
          style="color:var(--text-primary);border-color:var(--border-subtle)"
          @change="deckStore.selectDeck(selectedDeckId)"
        >
          <option v-for="d in deckStore.allDecks" :key="d.deck_id" :value="d.deck_id">
            {{ d.name }}
          </option>
        </select>
        <button
          class="px-3 py-2 rounded-md text-sm font-bold"
          :class="deckStore.isDirty
            ? 'bg-yellow-600 hover:bg-yellow-500 text-white'
            : 'bg-gray-700 text-gray-500 cursor-not-allowed'"
          :disabled="!deckStore.isDirty"
          @click="deckStore.saveDeck()"
        >
          保存
        </button>
      </div>

      <!-- 牌组统计 -->
      <div class="flex gap-4 text-sm">
        <div class="tno-panel px-4 py-2">
          <span style="color:var(--text-muted)">总攻击</span>
          <span class="ml-2 font-mono font-bold" style="color:var(--hp-red)">{{ deckStore.totalAttack }}</span>
        </div>
        <div class="tno-panel px-4 py-2">
          <span style="color:var(--text-muted)">总生命</span>
          <span class="ml-2 font-mono font-bold" style="color:var(--covenant)">{{ deckStore.totalHp }}</span>
        </div>
        <div class="tno-panel px-4 py-2">
          <span style="color:var(--text-muted)">平均费用</span>
          <span class="ml-2 font-mono font-bold" style="color:var(--energy-yellow)">{{ deckStore.avgCost.toFixed(1) }}</span>
        </div>
        <div class="tno-panel px-4 py-2">
          <span style="color:var(--text-muted)">卡牌数</span>
          <span class="ml-2 font-mono font-bold" :style="{ color: deckStore.deckCardCount >= 20 ? 'var(--rarity-3)' : 'var(--text-muted)' }">
            {{ deckStore.deckCardCount }} / 20
          </span>
        </div>
      </div>

      <!-- 20卡槽 -->
      <div class="flex-1 tno-panel rounded-lg p-4 overflow-y-auto">
        <p class="text-xs mb-3" style="color:var(--text-muted)">主战牌组（20张）</p>
        <div class="grid grid-cols-5 gap-3">
          <div
            v-for="slot in 20"
            :key="slot"
            class="aspect-[3/4] rounded-lg border-2 border-dashed flex items-center justify-center"
            :style="{ borderColor: slot <= deckStore.deckCardCount ? 'var(--border-subtle)' : 'var(--border-subtle)' }"
          >
            <template v-if="deckStore.currentDeck?.cards[slot - 1]">
              <UnitCard
                :card="deckStore.currentDeck.cards[slot-1].card"
                style="width:100%;height:100%"
                @click="deckStore.removeCardFromDeck(deckStore.currentDeck!.cards[slot-1].instance_id)"
              />
            </template>
            <span v-else class="text-xs" style="color:var(--text-muted)">{{ slot }}</span>
          </div>
        </div>
      </div>

      <!-- 3编制卡槽 -->
      <div class="tno-panel rounded-lg p-4">
        <p class="text-xs mb-3" style="color:var(--text-muted)">编制卡（3张）</p>
        <div class="flex gap-3">
          <div
            v-for="slot in 3"
            :key="slot"
            class="w-20 h-28 rounded-lg border-2 border-dashed flex items-center justify-center"
            style="border-color:var(--border-hot)"
          >
            <template v-if="deckStore.currentDeck?.lineup_cards[slot - 1]">
              <UnitCard
                :card="deckStore.currentDeck.lineup_cards[slot-1].card"
                style="width:100%;height:100%"
              />
            </template>
            <span v-else class="text-xs" style="color:var(--border-hot)">{{ slot }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- ====== 右侧：推荐配置 ====== -->
    <RecommendPanel
      class="w-72 flex-shrink-0 border-l overflow-y-auto"
      style="height:100vh;border-color:var(--border-subtle)"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useDeckStore } from '@/stores/deck'
import LibraryPanel  from './LibraryPanel.vue'
import RecommendPanel from './RecommendPanel.vue'
import UnitCard      from '@/components/common/UnitCard.vue'

const deckStore = useDeckStore()
const selectedDeckId = ref<number>(0)

onMounted(async () => {
  await deckStore.fetchDecks()
  if (deckStore.allDecks.length) selectedDeckId.value = deckStore.allDecks[0].deck_id
})
</script>
```

---

## 11. 性能优化方案

### 11.1 路由懒加载（首屏 < 3秒）

```ts
// router/index.ts 已使用
component: () => import('@/views/LoginView.vue')
```

Vite 自动 code-split，每个路由 chunk 独立。按估算：

| 路由 | 预估 JS |
|------|---------|
| /login | ~50 KB |
| /battle | ~200 KB（含 GSAP） |
| /packs | ~80 KB |
| /deck | ~120 KB |

首屏只加载 `/login` 或 `/battle`，其余路由按需加载。

### 11.2 卡图 WebP + Lazy Load

```vue
<!-- UnitCard.vue -->
<img
  :src="card.art_url"
  :alt="card.name"
  class="w-full h-full object-cover"
  loading="lazy"          <!-- 浏览器原生懒加载 -->
  decoding="async"        <!-- 解码异步，不阻塞主线程 -->
/>
```

构建阶段使用 Vite 插件将图片转 WebP：

```ts
// vite.config.ts
import vitePluginImage from 'vite-plugin-imagemin'

export default {
  plugins: [
    vitePluginImage({
      webp: { quality: 80 },
    }),
  ],
}
```

### 11.3 战场拖拽 60fps

文件：`src/composables/useDragDrop.ts`

```ts
import { ref, onUnmounted } from 'vue'
import type { UnitCard } from '@/types/card'

export function useDragDrop() {
  const isDragging = ref(false)
  const draggedCard = ref<UnitCard | null>(null)
  let rafId: number | null = null

  function startDrag(card: UnitCard): void {
    isDragging.value   = true
    draggedCard.value  = card
    // 立即设置拖拽数据
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      // fallback: 使用 dataTransfer
    }
  }

  function onDragMove(e: MouseEvent): void {
    if (!isDragging.value) return
    if (rafId !== null) return
    rafId = requestAnimationFrame(() => {
      // 更新 DOM（卡片预览跟随鼠标）
      updateDragPreview(e.clientX, e.clientY)
      rafId = null
    })
  }

  function endDrag(): void {
    isDragging.value  = false
    draggedCard.value = null
    if (rafId !== null) {
      cancelAnimationFrame(rafId)
      rafId = null
    }
  }

  function updateDragPreview(_x: number, _y: number): void {
    // 实际实现由组件内 DOM 操作
  }

  onUnmounted(endDrag)
  return { isDragging, draggedCard, startDrag, onDragMove, endDrag }
}
```

### 11.4 WebSocket 重连机制

详见 `src/composables/useGameWs.ts`（第8节）：
- 断线后每 5 秒重试，最多 3 次
- 重连期间队列缓冲待发消息（可选增强）

### 11.5 战斗日志虚拟滚动

文件：`src/composables/useVirtualScroll.ts`

```ts
import { ref, computed, onMounted, onUnmounted, type Ref } from 'vue'

interface VirtualScrollOptions {
  containerRef: Ref<HTMLElement | null>
  itemHeight:   number
  overscan?:    number
}

export function useVirtualScroll<T>(
  items: Ref<T[]>,
  options: VirtualScrollOptions,
) {
  const { containerRef, itemHeight, overscan = 3 } = options
  const scrollTop = ref(0)
  const containerHeight = ref(0)

  const visibleCount = computed(() =>
    Math.ceil(containerHeight.value / itemHeight) + overscan * 2,
  )

  const startIndex = computed(() =>
    Math.max(0, Math.floor(scrollTop.value / itemHeight) - overscan),
  )

  const visibleItems = computed(() =>
    items.value.slice(startIndex.value, startIndex.value + visibleCount.value),
  )

  const totalHeight = computed(() => items.value.length * itemHeight)

  const offsetY = computed(() => startIndex.value * itemHeight)

  function onScroll(e: Event): void {
    scrollTop.value = (e.target as HTMLElement).scrollTop
  }

  function setup(): void {
    if (!containerRef.value) return
    containerHeight.value = containerRef.value.clientHeight
    containerRef.value.addEventListener('scroll', onScroll, { passive: true })
  }

  onMounted(setup)
  onUnmounted(() => {
    containerRef.value?.removeEventListener('scroll', onScroll)
  })

  return { visibleItems, totalHeight, offsetY, startIndex }
}
```

BattleLog.vue 中使用：

```vue
<template>
  <div ref="containerRef" class="overflow-y-auto">
    <div :style="{ height: `${totalHeight}px`, position: 'relative' }">
      <div :style="{ transform: `translateY(${offsetY}px)` }">
        <div
          v-for="item in visibleItems"
          :key="item.id"
          class="text-xs py-0.5 px-1"
          :style="{ color: logColor(item.type) }"
        >
          {{ item.message }}
        </div>
      </div>
    </div>
  </div>
</template>
```

---

## 12. 附录：完整色板速查表

| 用途 | 变量名 | 色值 |
|------|--------|------|
| App 根背景 | `--bg-primary` | `#121214` |
| 面板背景 | `--bg-panel` | `#1f1f23` |
| 默认边框 | `--border-subtle` | `#5c5c66` |
| 强调边框 | `--border-hot` | `#d9a341` |
| 主文字 | `--text-primary` | `#e8e0c8` |
| 次要文字 | `--text-secondary` | `#a8a094` |
| 弱化文字 | `--text-muted` | `#6b6b6e` |
| HP / 攻击 | `--hp-red` | `#c73838` |
| 国力 / 蓝条 | `--economy-blue` | `#4785d2` |
| 协约阵营 | `--covenant` | `#4d8cd9` |
| 同盟阵营 | `--alliance` | `#d94d4d` |
| 中立阵营 | `--neutral` | `#999988` |
| ★ 普通 | `--rarity-1` | `#888888` |
| ★★ 银灰 | `--rarity-2` | `#b0b0b0` |
| ★★★ 绿 | `--rarity-3` | `#6db47e` |
| ★★★★ 蓝 | `--rarity-4` | `#4a90e2` |
| ★★★★★ 紫 | `--rarity-5` | `#b366d9` |
| ★★★★★★ 金 | `--rarity-6` | `#e89940` |
